import csv
from pathlib import Path

from csv_analyzer.presentation.cli import main


EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


def test_clean_example_profiles_and_validates(capsys) -> None:
    source = EXAMPLES / "customers.csv"

    profile_exit_code = main(["profile", str(source)])
    profile_output = capsys.readouterr().out
    validation_exit_code = main(
        [
            "validate",
            str(source),
            "--required-column",
            "customer_id",
            "--unique-column",
            "customer_id",
        ]
    )
    validation_output = capsys.readouterr().out

    assert profile_exit_code == 0
    assert "Rows: 3" in profile_output
    assert "Columns: 5" in profile_output
    assert validation_exit_code == 0
    assert "Validation passed" in validation_output


def test_messy_example_reports_issues_and_cleans_to_valid_example(capsys, tmp_path) -> None:
    source = EXAMPLES / "customers_messy.csv"
    output = tmp_path / "customers_cleaned.csv"

    validation_exit_code = main(
        [
            "validate",
            str(source),
            "--required-column",
            "customer_id",
            "--unique-column",
            "customer_id",
        ]
    )
    validation_output = capsys.readouterr().out
    cleaning_exit_code = main(
        [
            "clean",
            str(source),
            "--output",
            str(output),
            "--trim-whitespace",
            "--drop-empty-rows",
            "--drop-duplicate-rows",
        ]
    )
    cleaning_output = capsys.readouterr().out

    with (EXAMPLES / "customers.csv").open(encoding="utf-8", newline="") as file:
        expected_rows = list(csv.reader(file))
    with output.open(encoding="utf-8", newline="") as file:
        cleaned_rows = list(csv.reader(file))

    assert validation_exit_code == 1
    assert "missing_values" in validation_output
    assert "duplicate_rows" in validation_output
    assert "duplicate_values" in validation_output
    assert cleaning_exit_code == 0
    assert "Empty rows removed: 1" in cleaning_output
    assert "Duplicate rows removed: 1" in cleaning_output
    assert cleaned_rows == expected_rows
