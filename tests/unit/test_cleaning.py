import pytest

from csv_analyzer.domain.cleaning import (
    CleaningOptions,
    CsvCleaningError,
    clean_table,
)


def test_clean_table_applies_trim_drop_empty_and_deduplicate_in_order() -> None:
    cleaned = clean_table(
        ("id", "name"),
        (
            (" 1 ", " Ari "),
            ("1", "Ari"),
            ("", "   "),
            ("2", "Bea"),
        ),
        CleaningOptions(
            trim_whitespace=True,
            drop_empty_rows=True,
            drop_duplicate_rows=True,
        ),
    )

    assert cleaned.headers == ("id", "name")
    assert cleaned.rows == (("1", "Ari"), ("2", "Bea"))
    assert cleaned.removed_empty_rows == 1
    assert cleaned.removed_duplicate_rows == 1


def test_clean_table_selects_columns_in_requested_order_before_deduplication() -> None:
    cleaned = clean_table(
        ("id", "name", "city"),
        (("1", "Ari", "Rome"), ("1", "Ari", "Lima")),
        CleaningOptions(
            drop_duplicate_rows=True,
            selected_columns=("name", "id"),
        ),
    )

    assert cleaned.headers == ("name", "id")
    assert cleaned.rows == (("Ari", "1"),)
    assert cleaned.removed_duplicate_rows == 1


@pytest.mark.parametrize(
    "selected_columns",
    [("missing",), ("id", "id")],
)
def test_clean_table_rejects_unknown_or_repeated_columns(selected_columns) -> None:
    with pytest.raises(CsvCleaningError):
        clean_table(
            ("id",),
            (("1",),),
            CleaningOptions(selected_columns=selected_columns),
        )
