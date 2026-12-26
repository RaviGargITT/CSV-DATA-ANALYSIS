import secrets

from csv_analyzer.application.access_control import (
    require_permission,
    validate_username,
)
from csv_analyzer.domain.access_control import (
    AuthenticationError,
    ProtectedAction,
    UserRole,
    UserSession,
)
from csv_analyzer.infrastructure.password_hasher import (
    hash_password,
    verify_password,
)
from csv_analyzer.infrastructure.security_repository import (
    AuditEvent,
    InitialSetupAlreadyComplete,
    SecurityRepository,
    SecurityStoreError,
    hash_session_token,
)


class AccountManagementError(Exception):
    """Raised when an account cannot be provisioned."""


def setup_initial_maintainer(
    repository: SecurityRepository,
    username: str,
    password: str,
) -> None:
    normalized_username: str | None = None
    try:
        normalized_username = validate_username(username)
        _validate_password(password)
        repository.create_initial_maintainer(
            normalized_username,
            hash_password(password),
        )
    except (ValueError, InitialSetupAlreadyComplete) as error:
        repository.record_audit_event(
            normalized_username,
            None,
            "account.initial_setup",
            "denied",
            {"reason": str(error)},
        )
        raise AccountManagementError(str(error)) from error
    repository.record_audit_event(
        normalized_username,
        UserRole.MAINTAINER,
        "account.initial_setup",
        "success",
    )


def authenticate(
    repository: SecurityRepository,
    username: str,
    password: str,
) -> UserSession:
    try:
        normalized_username = validate_username(username)
    except ValueError:
        normalized_username = ""
    user = repository.get_user(normalized_username) if normalized_username else None
    password_matches = verify_password(
        password,
        user.password_hash if user is not None else None,
    )
    if user is None or not password_matches:
        repository.record_audit_event(
            normalized_username or None,
            user.role if user is not None else None,
            "session.login",
            "denied",
            {"reason": "invalid credentials"},
        )
        raise AuthenticationError("Invalid username or password.")

    token = secrets.token_urlsafe(32)
    repository.create_session(hash_session_token(token), user.username)
    repository.record_audit_event(
        user.username,
        user.role,
        "session.login",
        "success",
    )
    return UserSession(token)


def end_session(repository: SecurityRepository, session: UserSession) -> None:
    repository.end_session(hash_session_token(session.token))


def create_user(
    repository: SecurityRepository,
    session: UserSession,
    username: str,
    role: UserRole,
    password: str,
) -> None:
    principal = require_permission(repository, session, ProtectedAction.ADD_USER)
    try:
        normalized_username = validate_username(username)
        if normalized_username.casefold() == principal.username.casefold():
            raise ValueError("You cannot assign a role to your own account.")
        _validate_password(password)
        repository.create_user(
            normalized_username,
            role,
            hash_password(password),
        )
    except ValueError as error:
        _record_account_failure(repository, principal.username, principal.role, str(error))
        raise AccountManagementError(str(error)) from error
    except SecurityStoreError as error:
        _record_account_failure(repository, principal.username, principal.role, str(error))
        raise AccountManagementError(str(error)) from error
    repository.record_audit_event(
        principal.username,
        principal.role,
        ProtectedAction.ADD_USER.value,
        "success",
        {"created_username": normalized_username, "assigned_role": role.value},
    )


def list_history(
    repository: SecurityRepository,
    session: UserSession,
    include_all: bool,
    limit: int = 100,
) -> tuple[AuditEvent, ...]:
    if not 1 <= limit <= 500:
        raise ValueError("Audit history limit must be between 1 and 500.")
    action = (
        ProtectedAction.VIEW_ALL_HISTORY
        if include_all
        else ProtectedAction.VIEW_OWN_HISTORY
    )
    principal = require_permission(repository, session, action)
    events = repository.list_audit_events(
        username=None if include_all else principal.username,
        limit=limit,
    )
    repository.record_audit_event(
        principal.username,
        principal.role,
        action.value,
        "success",
    )
    return events


def _record_account_failure(
    repository: SecurityRepository,
    username: str,
    role: UserRole,
    reason: str,
) -> None:
    repository.record_audit_event(
        username,
        role,
        ProtectedAction.ADD_USER.value,
        "failed",
        {"error": reason},
    )


def _validate_password(password: str) -> None:
    if len(password) < 12:
        raise ValueError("Password must be at least 12 characters long.")
