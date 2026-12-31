from csv_analyzer.presentation.cli import main
from csv_analyzer.infrastructure.security_repository import SecurityRepository, database_path


def test_reviewer_can_profile_but_cannot_clean(capsys, monkeypatch, tmp_path) -> None:
    repository = SecurityRepository(database_path())
    assert main(["user", "add", "reviewer", "--role", "reviewer"]) == 0
    capsys.readouterr()
    monkeypatch.setattr("builtins.input", lambda prompt="": "reviewer")
    source = tmp_path / "input.csv"
    output = tmp_path / "cleaned.csv"
    source.write_text("id\n1\n", encoding="utf-8")

    profile_exit_code = main(["profile", str(source)])
    profile_output = capsys.readouterr().out
    clean_exit_code = main(
        ["clean", str(source), "--output", str(output), "--drop-duplicate-rows"]
    )
    clean_error = capsys.readouterr().err

    assert profile_exit_code == 0
    assert "Rows: 1" in profile_output
    assert clean_exit_code == 3
    assert "Access denied" in clean_error
    assert not output.exists()
    reviewer_events = repository.list_audit_events(username="reviewer")
    assert any(event.action == "profile" and event.outcome == "success" for event in reviewer_events)
    assert any(event.action == "clean" and event.outcome == "denied" for event in reviewer_events)


def test_reviewer_can_view_all_audit_history(capsys, monkeypatch, tmp_path) -> None:
    repository = SecurityRepository(database_path())
    assert main(["user", "add", "reviewer", "--role", "reviewer"]) == 0
    capsys.readouterr()
    monkeypatch.setattr("builtins.input", lambda prompt="": "reviewer")
    source = tmp_path / "input.csv"
    source.write_text("value\nreviewed\n", encoding="utf-8")
    assert main(["profile", str(source)]) == 0
    capsys.readouterr()

    exit_code = main(["history", "--all"])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "test-maintainer" in captured.out
    assert "reviewer" in captured.out
    reviewer_events = repository.list_audit_events(username="reviewer")
    assert any(
        event.action == "view_all_history" and event.outcome == "success"
        for event in reviewer_events
    )


def test_operator_cannot_view_all_audit_history(
    capsys,
    monkeypatch,
    tmp_path,
) -> None:
    repository = SecurityRepository(database_path())
    assert main(["user", "add", "operator", "--role", "operator"]) == 0
    capsys.readouterr()
    monkeypatch.setattr("builtins.input", lambda prompt="": "operator")

    exit_code = main(["history", "--all"])

    captured = capsys.readouterr()
    assert exit_code == 3
    assert "Access denied" in captured.err
    operator_events = repository.list_audit_events(username="operator")
    assert any(
        event.action == "view_all_history" and event.outcome == "denied"
        for event in operator_events
    )


def test_setup_command_creates_the_first_maintainer_account(
    capsys,
    monkeypatch,
    tmp_path,
) -> None:
    password = "correct horse battery staple"
    database = tmp_path / "first-setup.sqlite3"
    monkeypatch.setenv("CSV_ANALYZER_DB", str(database))
    monkeypatch.setattr("builtins.input", lambda prompt="": "first-admin")
    password_prompts = iter((password, password))
    monkeypatch.setattr(
        "csv_analyzer.presentation.password_input.read_password",
        lambda prompt="": next(password_prompts),
    )

    exit_code = main(["setup"])

    output = capsys.readouterr().out
    repository = SecurityRepository(database)
    user = repository.get_user("first-admin")
    assert exit_code == 0
    assert "Initial Maintainer account" in output
    assert user is not None
    assert user.role.value == "maintainer"


def test_protected_commands_explain_initial_setup_when_no_accounts_exist(
    capsys,
    monkeypatch,
    tmp_path,
) -> None:
    monkeypatch.setenv("CSV_ANALYZER_DB", str(tmp_path / "uninitialized.sqlite3"))

    exit_code = main(["profile", "unused.csv"])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "Run 'csv-analyzer setup'" in captured.err
