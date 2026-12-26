import json

from csv_analyzer.presentation.cli import main


def test_profile_command_outputs_json(capsys, tmp_path) -> None:
    source = tmp_path / "sample.csv"
    source.write_text("item,quantity\napple,2\npear,3\n", encoding="utf-8")

    exit_code = main(["profile", str(source), "--json"])

    captured = capsys.readouterr()
    result = json.loads(captured.out)
    assert exit_code == 0
    assert result["row_count"] == 2
    assert result["columns"][1]["inferred_type"] == "integer"


def test_profile_command_reports_invalid_input(capsys, tmp_path) -> None:
    exit_code = main(["profile", str(tmp_path / "missing.csv")])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "Error: Could not read CSV" in captured.err
