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
