import json

from csv_analyzer.presentation.cli import main


def test_report_command_generates_complete_bundle(capsys, tmp_path) -> None:
    source = tmp_path / "input.csv"
    output = tmp_path / "report"
    source.write_text("id,name\n1,Ari\n2,Bea\n", encoding="utf-8")

    exit_code = main(
        [
            "report",
            str(source),
            "--output-dir",
            str(output),
            "--required-column",
            "id",
            "--unique-column",
            "id",
        ]
    )

    result = capsys.readouterr()
    report = json.loads((output / "report.json").read_text(encoding="utf-8"))
    assert exit_code == 0
    assert "Detailed report generated" in result.out
    assert report["validation"]["is_valid"] is True
    assert (output / "report.pdf").read_bytes().startswith(b"%PDF-")
    assert (output / "report.html").is_file()
    assert (output / "summary.md").is_file()
    assert (output / "validation_rules.csv").is_file()
    assert (output / "audit_history.csv").is_file()


def test_report_command_preserves_existing_output_directory(capsys, tmp_path) -> None:
    source = tmp_path / "input.csv"
    output = tmp_path / "report"
    output.mkdir()
    sentinel = output / "keep.txt"
    sentinel.write_text("preserve", encoding="utf-8")
    source.write_text("id\n1\n", encoding="utf-8")

    exit_code = main(["report", str(source), "--output-dir", str(output)])

    result = capsys.readouterr()
    assert exit_code == 2
    assert "already exists" in result.err
    assert sentinel.read_text(encoding="utf-8") == "preserve"


def test_report_command_accepts_python_underscore_integers(capsys, tmp_path) -> None:
    source = tmp_path / "underscores.csv"
    output = tmp_path / "underscore-report"
    source.write_text("quantity\n1_000\n2_500\n", encoding="utf-8")

    exit_code = main(["report", str(source), "--output-dir", str(output)])

    result = capsys.readouterr()
    report = json.loads((output / "report.json").read_text(encoding="utf-8"))
    assert exit_code == 0
    assert "Detailed report generated" in result.out
    assert report["columns"][0]["inferred_type"] == "integer"


def test_reviewer_is_allowed_to_generate_reports(capsys, monkeypatch, tmp_path) -> None:
    from csv_analyzer.application.authentication import authenticate, create_user
    from csv_analyzer.domain.access_control import UserRole
    from csv_analyzer.infrastructure.security_repository import (
        SecurityRepository,
        database_path,
    )

    repository = SecurityRepository(database_path())
    maintainer_session = authenticate(
        repository,
        "test-maintainer",
        "correct horse battery staple",
    )
    create_user(
        repository,
        maintainer_session,
        "reviewer",
        UserRole.REVIEWER,
        "reviewer password",
    )
    monkeypatch.setattr("builtins.input", lambda prompt="": "reviewer")
    monkeypatch.setattr(
        "csv_analyzer.presentation.password_input.read_password",
        lambda prompt="": "reviewer password",
    )
    source = tmp_path / "input.csv"
    output = tmp_path / "report"
    source.write_text("id\n1\n", encoding="utf-8")
    repository.record_audit_event(
        "operator",
        None,
        "operator.test",
        "success",
    )

    exit_code = main(["report", str(source), "--output-dir", str(output)])

    result = capsys.readouterr()
    report = json.loads((output / "report.json").read_text(encoding="utf-8"))
    report_users = {
        event["username"] for event in report["audit_history"]
    }
    assert exit_code == 0
    assert "Detailed report generated" in result.out
    assert "test-maintainer" in report_users
    assert "operator" in report_users
    assert "reviewer" in report_users
