import json

from csv_analyzer.presentation.cli import main


def test_analyze_command_outputs_quality_and_summaries(capsys, tmp_path) -> None:
    source = tmp_path / "sample.csv"
    source.write_text(
        "amount,category\n10,blue\n20,blue\n,\n",
        encoding="utf-8",
    )

    exit_code = main(["analyze", str(source)])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "sum: 30" in output
    assert "blue: 2" in output
    assert "Data quality score:" in output
    assert "Completeness:" in output
    assert "Row uniqueness:" in output


def test_analyze_command_json_contains_score_formula(capsys, tmp_path) -> None:
    source = tmp_path / "sample.csv"
    source.write_text("id\n1\n1\n", encoding="utf-8")

    exit_code = main(["analyze", str(source), "--json"])

    report = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert report["columns"][0]["total"] == 2
    assert report["quality"]["score"] == 75
    assert "Overall =" in report["quality"]["formula"]
