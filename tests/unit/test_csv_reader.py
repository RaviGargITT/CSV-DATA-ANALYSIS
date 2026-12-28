from datetime import datetime

import pytest
from openpyxl import Workbook

from csv_analyzer.infrastructure.csv_reader import (
    CsvInputError,
    read_csv,
    read_table,
)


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


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (b"%PDF-1.7", "PDF document"),
        (b"<!doctype html><html>", "HTML, not a tabular CSV"),
        (b'{"records": [{"name": "Ari"}]}', "JSON document"),
        (b"PK\x03\x04not-a-csv", "Excel/ZIP workbook"),
        (b"\x00\x01binary", "contains binary data"),
        (b"\xff\xfeu\x00t\x00f\x00-\x001\x006\x00", "uses UTF-16"),
    ],
)
def test_read_csv_rejects_known_non_csv_content(
    tmp_path,
    content: bytes,
    message: str,
) -> None:
    source = tmp_path / "wrong-content.csv"
    source.write_bytes(content)

    with pytest.raises(CsvInputError, match=message):
        read_csv(source)


@pytest.mark.parametrize("content", ["name\n", "name\n\n", 'name\n""\n'])
def test_read_csv_rejects_missing_or_blank_data_records(tmp_path, content) -> None:
    source = tmp_path / "no-data.csv"
    source.write_text(content, encoding="utf-8")

    with pytest.raises(CsvInputError, match="no data records|no nonblank data values"):
        read_csv(source)


def test_read_csv_keeps_valid_single_column_text_datasets(tmp_path) -> None:
    source = tmp_path / "comments.csv"
    source.write_text("comment\nfirst note\nsecond note\n", encoding="utf-8")

    table = read_csv(source)

    assert table.headers == ("comment",)
    assert table.rows == (("first note",), ("second note",))


def test_read_table_reads_active_xlsx_sheet_and_normalizes_cells(tmp_path) -> None:
    source = tmp_path / "input.xlsx"
    workbook = Workbook()
    workbook.active.title = "Unused"
    active = workbook.create_sheet("Data")
    active.append(["name", "created", "enabled"])
    active.append(["Ari", datetime(2024, 1, 2), True])
    active.append([None, None, None])
    workbook.active = 1
    workbook.save(source)

    table = read_table(source)

    assert table.headers == ("name", "created", "enabled")
    assert table.rows == (("Ari", "2024-01-02T00:00:00", "true"),)


def test_read_table_rejects_empty_xlsx_sheet(tmp_path) -> None:
    source = tmp_path / "empty.xlsx"
    Workbook().save(source)

    with pytest.raises(CsvInputError, match="is empty"):
        read_table(source)


def test_read_table_rejects_xlsx_with_headers_but_no_records(tmp_path) -> None:
    source = tmp_path / "headers-only.xlsx"
    workbook = Workbook()
    workbook.active.append(["name", "age"])
    workbook.save(source)

    with pytest.raises(CsvInputError, match="no data records"):
        read_table(source)


def test_read_table_rejects_formula_without_cached_result(tmp_path) -> None:
    source = tmp_path / "formula.xlsx"
    workbook = Workbook()
    workbook.active.append(["value"])
    workbook.active.append(["=1+2"])
    workbook.save(source)

    with pytest.raises(CsvInputError, match="formula without a cached result"):
        read_table(source)


@pytest.mark.parametrize(
    ("headers", "message"),
    [
        (["name", None, "age"], "blank column name"),
        (["name", "name"], "duplicate column names"),
    ],
)
def test_read_table_rejects_invalid_xlsx_headers(
    tmp_path,
    headers: list[str | None],
    message: str,
) -> None:
    source = tmp_path / "invalid.xlsx"
    workbook = Workbook()
    workbook.active.append(headers)
    workbook.active.append(["Ari", "value"])
    workbook.save(source)

    with pytest.raises(CsvInputError, match=message):
        read_table(source)


def test_read_table_rejects_values_beyond_xlsx_headers(tmp_path) -> None:
    source = tmp_path / "wide-row.xlsx"
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.append(["name"])
    worksheet["C2"] = "unexpected"
    workbook.save(source)

    with pytest.raises(CsvInputError, match="expected 1"):
        read_table(source)


def test_read_table_rejects_corrupt_xlsx(tmp_path) -> None:
    source = tmp_path / "corrupt.xlsx"
    source.write_bytes(b"not an Excel workbook")

    with pytest.raises(CsvInputError, match="Could not read Excel workbook"):
        read_table(source)


def test_read_table_rejects_excel_error_cells(tmp_path) -> None:
    source = tmp_path / "error.xlsx"
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.append(["value"])
    worksheet["A2"] = "#N/A"
    worksheet["A2"].data_type = "e"
    workbook.save(source)

    with pytest.raises(CsvInputError, match="contains the error value"):
        read_table(source)


def test_read_table_rejects_unsupported_extensions(tmp_path) -> None:
    with pytest.raises(CsvInputError, match="Use a .csv or .xlsx file"):
        read_table(tmp_path / "legacy.xls")
