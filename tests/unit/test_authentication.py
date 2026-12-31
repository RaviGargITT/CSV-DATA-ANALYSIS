import sqlite3

import pytest

from csv_analyzer.application.authentication import (
    AccountManagementError,
    authenticate,
    create_user,
    end_session,
    setup_initial_maintainer,
)
from csv_analyzer.domain.access_control import AuthenticationError, AuthorizationError
from csv_analyzer.domain.access_control import ProtectedAction, UserRole, UserSession
from csv_analyzer.domain.cleaning import CleaningOptions
from csv_analyzer.domain.access_control import role_allows
from csv_analyzer.application.clean_csv import clean_csv
from csv_analyzer.infrastructure.security_repository import SecurityRepository


PASSWORD = "correct horse battery staple"


@pytest.fixture(autouse=True)
def faster_password_hashing_in_tests(monkeypatch) -> None:
    monkeypatch.setattr("csv_analyzer.infrastructure.password_hasher._ITERATIONS", 10_000)


def test_initial_setup_stores_a_password_verifier_and_can_only_run_once(tmp_path) -> None:
    repository = SecurityRepository(tmp_path / "security.sqlite3")

    setup_initial_maintainer(repository, "primary-admin", PASSWORD)

    user = repository.get_user("primary-admin")
    assert user is not None
    assert user.role is UserRole.MAINTAINER
    assert user.password_hash != PASSWORD
    assert user.password_hash.startswith("pbkdf2_sha256$")
    with pytest.raises(AccountManagementError, match="already been completed"):
        setup_initial_maintainer(repository, "another-admin", PASSWORD)
    assert repository.user_count() == 1


def test_authentication_records_success_and_denied_signins(tmp_path) -> None:
    repository = SecurityRepository(tmp_path / "security.sqlite3")
    setup_initial_maintainer(repository, "primary-admin", PASSWORD)

    session = authenticate(repository, "primary-admin", PASSWORD)
    with pytest.raises(AuthenticationError, match="Invalid username"):
        authenticate(repository, "primary-admin", "wrong password")
    end_session(repository, session)

    events = repository.list_audit_events(username="primary-admin")
    assert [(event.action, event.outcome) for event in events[:3]] == [
        ("session.logout", "success"),
        ("session.login", "denied"),
        ("session.login", "success"),
    ]


def test_invalid_login_names_are_not_written_to_audit_history(tmp_path) -> None:
    repository = SecurityRepository(tmp_path / "security.sqlite3")

    with pytest.raises(AuthenticationError):
        authenticate(repository, "\u001b[31mforged-user", "bad password")

    event = repository.list_audit_events()[0]
    assert event.username is None
    assert event.outcome == "denied"


def test_reviewer_is_denied_cleaning_at_service_layer_and_audited(tmp_path) -> None:
    repository = SecurityRepository(tmp_path / "security.sqlite3")
    setup_initial_maintainer(repository, "primary-admin", PASSWORD)
    maintainer_session = authenticate(repository, "primary-admin", PASSWORD)
    create_user(
        repository,
        maintainer_session,
        "read-only",
        UserRole.REVIEWER,
        PASSWORD,
    )
    end_session(repository, maintainer_session)
    reviewer_session = authenticate(repository, "read-only", PASSWORD)
    source = tmp_path / "source.csv"
    output = tmp_path / "cleaned.csv"
    source.write_text("id\n1\n", encoding="utf-8")

    with pytest.raises(AuthorizationError, match="not allowed"):
        clean_csv(
            source,
            output,
            CleaningOptions(drop_duplicate_rows=True),
            reviewer_session,
            repository,
        )

    end_session(repository, reviewer_session)
    assert not output.exists()
    denied_events = [
        event
        for event in repository.list_audit_events(username="read-only")
        if event.action == ProtectedAction.CLEAN.value
    ]
    assert len(denied_events) == 1
    assert denied_events[0].outcome == "denied"


def test_existing_user_cannot_assign_a_new_role_to_themselves(tmp_path) -> None:
    repository = SecurityRepository(tmp_path / "security.sqlite3")
    setup_initial_maintainer(repository, "primary-admin", PASSWORD)
    session = authenticate(repository, "primary-admin", PASSWORD)

    with pytest.raises(AccountManagementError, match="your own account"):
        create_user(
            repository,
            session,
            "PRIMARY-ADMIN",
            UserRole.OPERATOR,
            PASSWORD,
        )

    assert repository.get_user("primary-admin").role is UserRole.MAINTAINER


def test_role_permission_matrix_keeps_reviewers_read_only() -> None:
    assert role_allows(UserRole.REVIEWER, ProtectedAction.PROFILE)
    assert role_allows(UserRole.REVIEWER, ProtectedAction.VALIDATE)
    assert role_allows(UserRole.REVIEWER, ProtectedAction.VIEW_ALL_HISTORY)
    assert not role_allows(UserRole.OPERATOR, ProtectedAction.VIEW_ALL_HISTORY)
    assert not role_allows(UserRole.REVIEWER, ProtectedAction.CLEAN)
    assert not role_allows(UserRole.REVIEWER, ProtectedAction.RUN_WORKFLOW)
    assert role_allows(UserRole.MAINTAINER, ProtectedAction.ADD_USER)
    assert role_allows(UserRole.MAINTAINER, ProtectedAction.VIEW_ALL_HISTORY)


def test_audit_events_reject_update_and_delete(tmp_path) -> None:
    database = tmp_path / "security.sqlite3"
    repository = SecurityRepository(database)
    repository.record_audit_event(
        "auditor",
        UserRole.REVIEWER,
        "test.action",
        "success",
    )

    with sqlite3.connect(database) as connection:
        with pytest.raises(sqlite3.IntegrityError, match="immutable"):
            connection.execute("UPDATE audit_events SET action = 'changed'")
        with pytest.raises(sqlite3.IntegrityError, match="immutable"):
            connection.execute("DELETE FROM audit_events")


def test_invalid_session_is_denied_and_audited(tmp_path) -> None:
    repository = SecurityRepository(tmp_path / "security.sqlite3")

    from csv_analyzer.application.access_control import require_permission

    with pytest.raises(AuthorizationError, match="invalid or has expired"):
        require_permission(
            repository,
            UserSession("not-a-valid-session"),
            ProtectedAction.PROFILE,
        )

    event = repository.list_audit_events()[0]
    assert event.action == "profile"
    assert event.outcome == "denied"
    assert event.username is None
