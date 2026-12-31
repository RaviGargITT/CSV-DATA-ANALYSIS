from csv_analyzer.domain.profile import profile_rows


def test_profile_reports_column_statistics_and_duplicate_rows() -> None:
    profile = profile_rows(
        ("name", "age", "active", "note"),
        (
            ("Ari", "20", "true", ""),
            ("Bea", "30", "false", "ok"),
            ("Ari", "20", "true", ""),
        ),
    )

    assert profile.row_count == 3
    assert profile.column_count == 4
    assert profile.duplicate_row_count == 1
    assert profile.columns[0].inferred_type == "text"
    assert profile.columns[1].inferred_type == "integer"
    assert profile.columns[1].minimum == 20
    assert profile.columns[1].maximum == 30
    assert profile.columns[1].mean == 70 / 3
    assert profile.columns[2].inferred_type == "boolean"
    assert profile.columns[3].missing_count == 2


def test_profile_treats_non_finite_numeric_tokens_as_text() -> None:
    profile = profile_rows(
        ("measurement",),
        (("NaN",), ("Infinity",), ("-inf",)),
    )

    assert profile.columns[0].inferred_type == "text"
    assert profile.columns[0].minimum is None
    assert profile.columns[0].maximum is None


def test_profile_accepts_integer_tokens_with_python_numeric_underscores() -> None:
    profile = profile_rows(
        ("quantity",),
        (("1_000",), ("2_500",), ("-3_000",)),
    )

    assert profile.columns[0].inferred_type == "integer"
    assert profile.columns[0].minimum == -3000
    assert profile.columns[0].maximum == 2500
    assert profile.columns[0].mean == 500 / 3
