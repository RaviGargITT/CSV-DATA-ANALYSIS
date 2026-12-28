from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterator, Sequence
from zipfile import BadZipFile
from xml.etree.ElementTree import ParseError

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from csv_analyzer.infrastructure.csv_reader import (
    CsvInputError,
    CsvTable,
    _validate_data_records,
)


def read_xlsx(source: Path) -> CsvTable:
    formula_workbook = None
    value_workbook = None
    try:
        formula_workbook = load_workbook(source, read_only=True, data_only=False)
        value_workbook = load_workbook(source, read_only=True, data_only=True)
        formula_sheet = formula_workbook.active
        value_sheet = value_workbook.active
        formula_rows = iter(formula_sheet.iter_rows())
        value_rows = iter(value_sheet.iter_rows())
        try:
            formula_headers = next(formula_rows)
            value_headers = next(value_rows)
        except StopIteration as error:
            raise CsvInputError(
                f"Excel worksheet '{formula_sheet.title}' in '{source}' is empty; "
                "a header row is required."
            ) from error

        headers = _xlsx_headers(value_headers, source, formula_sheet.title)
        width = len(headers)
        _check_formula_values(
            formula_headers[:width],
            value_headers[:width],
            source,
            formula_sheet.title,
        )
        rows = _xlsx_rows(
            formula_rows,
            value_rows,
            width,
            source,
            formula_sheet.title,
        )
        _validate_data_records(
            rows,
            f"Excel worksheet '{formula_sheet.title}' in '{source}'",
        )
        return CsvTable(headers=headers, rows=rows)
    except CsvInputError:
        raise
    except (
        OSError,
        BadZipFile,
        InvalidFileException,
        ParseError,
        KeyError,
        ValueError,
    ) as error:
        raise CsvInputError(
            f"Could not read Excel workbook '{source}': {error}"
        ) from error
    finally:
        if formula_workbook is not None:
            formula_workbook.close()
        if value_workbook is not None:
            value_workbook.close()


def _xlsx_headers(
    cells: Sequence[Any],
    source: Path,
    sheet_name: str,
) -> tuple[str, ...]:
    headers = [_excel_text(cell.value) for cell in cells]
    while headers and not headers[-1].strip():
        headers.pop()
    if not headers or all(not header.strip() for header in headers):
        raise CsvInputError(
            f"Excel worksheet '{sheet_name}' in '{source}' has no usable header row."
        )
    if any(not header.strip() for header in headers):
        raise CsvInputError(
            f"Excel worksheet '{sheet_name}' in '{source}' contains a blank column name."
        )
    if len(set(headers)) != len(headers):
        raise CsvInputError(
            f"Excel worksheet '{sheet_name}' in '{source}' contains duplicate column names."
        )
    return tuple(headers)


def _xlsx_rows(
    formula_rows: Iterator[tuple[Any, ...]],
    value_rows: Iterator[tuple[Any, ...]],
    width: int,
    source: Path,
    sheet_name: str,
) -> tuple[tuple[str, ...], ...]:
    rows = []
    for row_number, (formula_cells, value_cells) in enumerate(
        zip(formula_rows, value_rows),
        start=2,
    ):
        _check_formula_values(
            formula_cells[:width],
            value_cells[:width],
            source,
            sheet_name,
        )
        values = [_excel_text(cell.value) for cell in value_cells]
        while values and not values[-1].strip():
            values.pop()
        if not values:
            continue
        if len(values) > width:
            raise CsvInputError(
                f"Excel worksheet '{sheet_name}' in '{source}' has {len(values)} "
                f"values at row {row_number}; expected {width}."
            )
        if len(values) < width:
            values.extend([""] * (width - len(values)))
        rows.append(tuple(values))
    return tuple(rows)


def _check_formula_values(
    formula_cells: Sequence[Any],
    value_cells: Sequence[Any],
    source: Path,
    sheet_name: str,
) -> None:
    for formula_cell, value_cell in zip(formula_cells, value_cells):
        if formula_cell.data_type == "f" and value_cell.value is None:
            raise CsvInputError(
                f"Excel cell {formula_cell.coordinate} in worksheet '{sheet_name}' "
                f"of '{source}' contains a formula without a cached result. "
                "Open and recalculate the workbook in Excel, save it, and retry."
            )
        if value_cell.data_type == "e":
            raise CsvInputError(
                f"Excel cell {value_cell.coordinate} in worksheet '{sheet_name}' "
                f"of '{source}' contains the error value '{value_cell.value}'."
            )


def _excel_text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)
