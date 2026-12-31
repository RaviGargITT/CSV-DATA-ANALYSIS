import pytest

from csv_analyzer.domain.analysis import analyze_table


def test_analyze_table_summarizes_numeric_and_categorical_columns() -> None:
    report = analyze_table(
        ("amount", "category"),
        (("10", "blue"), ("20", "blue"), ("", "red"), ("20", "green")),
    )

    amount = report.columns[0]
    category = report.columns[1]
    assert report.row_count == 4
    assert amount.inferred_type == "integer"
    assert amount.present_count == 3
    assert amount.missing_count == 1
    assert amount.minimum == 10
    assert amount.maximum == 20
    assert amount.total == 50
    assert amount.mean == pytest.approx(50 / 3)
    assert [(value.value, value.count) for value in category.top_values] == [
        ("blue", 2),
        ("green", 1),
        ("red", 1),
    ]


def test_quality_score_explains_completeness_and_duplicate_rows() -> None:
    report = analyze_table(
        ("id", "amount"),
        (("1", "5"), ("2", ""), ("2", "")),
    )

    assert report.quality.completeness_score == pytest.approx(4 / 6 * 100)
    assert report.quality.row_uniqueness_score == pytest.approx(2 / 3 * 100)
    assert report.quality.score == pytest.approx(
        (4 / 6 * 100 + 2 / 3 * 100) / 2
    )
    assert "2 missing of 6 data cells" in report.quality.explanation
    assert "1 duplicate rows of 3" in report.quality.explanation


def test_quality_score_is_not_applicable_without_data_rows() -> None:
    report = analyze_table(("id",), ())

    assert report.quality.score is None
    assert report.quality.completeness_score is None
    assert report.quality.row_uniqueness_score is None
    assert "No data rows" in report.quality.explanation


def test_analysis_reports_when_float_total_exceeds_finite_range() -> None:
    report = analyze_table(
        ("measurement",),
        (("1.7e308",), ("1.7e308",)),
    )

    assert report.columns[0].inferred_type == "number"
    assert report.columns[0].minimum == 1.7e308
    assert report.columns[0].maximum == 1.7e308
    assert report.columns[0].total is None
    assert report.columns[0].total_note is not None


def test_analysis_accepts_integer_tokens_with_python_numeric_underscores() -> None:
    report = analyze_table(
        ("quantity",),
        (("1_000",), ("2_500",), ("-3_000",)),
    )

    column = report.columns[0]
    assert column.inferred_type == "integer"
    assert column.minimum == -3000
    assert column.maximum == 2500
    assert column.total == 500
