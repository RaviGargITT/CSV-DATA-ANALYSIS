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


def test_profile_command_accepts_python_underscore_integers(capsys, tmp_path) -> None:
    source = tmp_path / "underscores.csv"
    source.write_text("quantity\n1_000\n2_500\n", encoding="utf-8")

    exit_code = main(["profile", str(source), "--json"])

    captured = capsys.readouterr()
    result = json.loads(captured.out)
    assert exit_code == 0
    assert result["columns"][0]["inferred_type"] == "integer"
    assert result["columns"][0]["minimum"] == 1000
    assert result["columns"][0]["maximum"] == 2500


def test_profile_command_catches_unexpected_parse_errors(
    capsys,
    monkeypatch,
    tmp_path,
) -> None:
    source = tmp_path / "unexpected.csv"
    source.write_text("value\n1\n", encoding="utf-8")

    def raise_parse_error(*args, **kwargs):
        raise ValueError("unexpected parser failure")

    monkeypatch.setattr(
        "csv_analyzer.presentation.cli.profile_csv",
        raise_parse_error,
    )

    exit_code = main(["profile", str(source)])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "unexpected parser failure" in captured.err
    assert "Traceback" not in captured.err
