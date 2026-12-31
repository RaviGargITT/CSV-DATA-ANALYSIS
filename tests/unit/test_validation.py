from csv_analyzer.domain.validation import validate_table


def test_validate_table_reports_missing_values_duplicate_rows_and_missing_columns() -> None:
    report = validate_table(
        ("id", "name"),
        (("1", "Ari"), ("2", ""), ("2", "")),
        required_columns=("id", "email"),
    )

    assert not report.is_valid
    assert [(issue.code, issue.column, issue.count) for issue in report.issues] == [
        ("missing_required_column", "email", 1),
        ("missing_values", "name", 2),
        ("duplicate_rows", None, 1),
    ]


def test_validate_table_checks_uniqueness_and_ignores_blank_unique_values() -> None:
    report = validate_table(
        ("id",),
        (("A",), ("A",), ("",), ("",)),
        unique_columns=("id",),
    )

    issues_by_code = {issue.code: issue for issue in report.issues}
    assert issues_by_code["missing_values"].count == 2
    assert issues_by_code["duplicate_rows"].count == 2
    assert issues_by_code["duplicate_values"].count == 1


def test_validate_table_passes_when_no_rules_find_issues() -> None:
    report = validate_table(
        ("id",),
        (("1",), ("2",)),
        required_columns=("id",),
        unique_columns=("id",),
    )

    assert report.is_valid
    assert report.to_dict() == {"is_valid": True, "issues": []}


def test_validate_table_reports_unknown_unique_column() -> None:
    report = validate_table(("id",), (("1",),), unique_columns=("email",))

    assert report.issues[0].code == "unknown_unique_column"
