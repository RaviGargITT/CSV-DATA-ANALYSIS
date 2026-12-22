import pytest

from csv_analyzer.infrastructure.csv_reader import CsvInputError, read_csv


def test_read_csv_accepts_utf8_bom_and_skips_blank_lines(tmp_path) -> None:
    source = tmp_path / "input.csv"
    source.write_text("\ufeffcity,population\n\nRiverton,12\n", encoding="utf-8")

    table = read_csv(source)

    assert table.headers == ("city", "population")
    assert table.rows == (("Riverton", "12"),)


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("", "is empty"),
        ("name,,age\nAri,x,20\n", "blank column"),
        ("name,name\nAri,Bea\n", "duplicate column"),
        ("name,age\nAri\n", "expected 2"),
    ],
)
def test_read_csv_rejects_invalid_structure(tmp_path, content, message) -> None:
    source = tmp_path / "invalid.csv"
    source.write_text(content, encoding="utf-8")

    with pytest.raises(CsvInputError, match=message):
        read_csv(source)


def test_read_csv_reports_missing_file(tmp_path) -> None:
    with pytest.raises(CsvInputError, match="Could not read CSV"):
        read_csv(tmp_path / "missing.csv")
