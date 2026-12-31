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


def test_analyze_command_accepts_python_underscore_integers(capsys, tmp_path) -> None:
    source = tmp_path / "underscores.csv"
    source.write_text("quantity\n1_000\n2_500\n", encoding="utf-8")

    exit_code = main(["analyze", str(source), "--json"])

    report = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert report["columns"][0]["inferred_type"] == "integer"
    assert report["columns"][0]["total"] == 3500


def test_analyze_command_rejects_a_non_tabular_document(capsys, tmp_path) -> None:
    source = tmp_path / "not-data.csv"
    source.write_text("<html><body>not a dataset</body></html>", encoding="utf-8")

    exit_code = main(["analyze", str(source)])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "HTML, not a tabular CSV" in captured.err


def test_analyze_command_json_contains_score_formula(capsys, tmp_path) -> None:
    source = tmp_path / "sample.csv"
    source.write_text("id\n1\n1\n", encoding="utf-8")

    exit_code = main(["analyze", str(source), "--json"])

    report = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert report["columns"][0]["total"] == 2
    assert report["quality"]["score"] == 75
    assert "Overall =" in report["quality"]["formula"]


def test_analyze_command_outputs_strict_json_for_non_finite_tokens(
    capsys,
    tmp_path,
) -> None:
    source = tmp_path / "sample.csv"
    source.write_text("measurement\nNaN\nInfinity\n", encoding="utf-8")

    exit_code = main(["analyze", str(source), "--json"])

    report = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert report["columns"][0]["inferred_type"] == "text"
    assert report["columns"][0]["top_values"][0]["value"] == "Infinity"


def test_analyze_command_json_explains_overflowing_float_total(
    capsys,
    tmp_path,
) -> None:
    source = tmp_path / "sample.csv"
    source.write_text("measurement\n1.7e308\n1.7e308\n", encoding="utf-8")

    exit_code = main(["analyze", str(source), "--json"])

    report = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert report["columns"][0]["total"] is None
    assert "exceeds" in report["columns"][0]["total_note"]
