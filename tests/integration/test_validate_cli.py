import json

from csv_analyzer.presentation.cli import main


def test_validate_command_reports_findings_and_returns_failure_status(capsys, tmp_path) -> None:
    source = tmp_path / "invalid.csv"
    source.write_text("id,name\n1,Ari\n1,\n", encoding="utf-8")

    exit_code = main(
        [
            "validate",
            str(source),
            "--required-column",
            "email",
            "--unique-column",
            "id",
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 1
    assert "missing_values" in captured.out
    assert "missing_required_column" in captured.out
    assert "duplicate_values" in captured.out


def test_validate_command_emits_json_for_valid_csv(capsys, tmp_path) -> None:
    source = tmp_path / "valid.csv"
    source.write_text("id,name\n1,Ari\n2,Bea\n", encoding="utf-8")

    exit_code = main(["validate", str(source), "--unique-column", "id", "--json"])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert json.loads(captured.out) == {"is_valid": True, "issues": []}
