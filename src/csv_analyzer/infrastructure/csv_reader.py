import csv
from dataclasses import dataclass
from pathlib import Path


class CsvInputError(Exception):
    """Raised when a supported input cannot be read as a usable table."""


@dataclass(frozen=True)
class CsvTable:
    headers: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]


def read_table(path: str | Path) -> CsvTable:
    source = Path(path)
    extension = source.suffix.casefold()
    if extension == ".xlsx":
        from csv_analyzer.infrastructure.excel_reader import read_xlsx

        return read_xlsx(source)
    if extension == ".csv":
        return read_csv(source)
    raise CsvInputError(
        f"Unsupported input format '{source.suffix or '(no extension)'}'. "
        "Use a .csv or .xlsx file."
    )


def read_csv(path: str | Path) -> CsvTable:
    source = Path(path)
    try:
        _validate_csv_signature(source)
        with source.open("r", encoding="utf-8-sig", newline="") as file:
            reader = csv.reader(file, strict=True)
            headers = _read_headers(reader, source)
            rows = _read_rows(reader, source, len(headers))
        _validate_data_records(rows, f"CSV file '{source}'")
    except (OSError, UnicodeDecodeError, csv.Error) as error:
        raise CsvInputError(f"Could not read CSV '{source}': {error}") from error

    return CsvTable(headers=headers, rows=rows)


def _validate_csv_signature(source: Path) -> None:
    with source.open("rb") as file:
        prefix = file.read(4096)

    if prefix.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise CsvInputError(
            f"CSV file '{source}' uses UTF-16 encoding. Convert it to UTF-8 and retry."
        )
    if prefix.startswith(b"PK\x03\x04"):
        raise CsvInputError(
            f"Input '{source}' appears to be an Excel/ZIP workbook, not a CSV. "
            "Use its .xlsx file extension."
        )
    if prefix.startswith(b"%PDF-"):
        raise CsvInputError(
            f"Input '{source}' is a PDF document, not a tabular CSV."
        )
    if b"\x00" in prefix:
        raise CsvInputError(
            f"Input '{source}' contains binary data, not a UTF-8 CSV."
        )

    text_prefix = prefix.decode("utf-8-sig", errors="ignore").lstrip().casefold()
    document_signatures = {
        "<!doctype html": "HTML",
        "<html": "HTML",
        "<?xml": "XML",
        "<svg": "SVG",
        "<table": "HTML",
    }
    for signature, format_name in document_signatures.items():
        if text_prefix.startswith(signature):
            raise CsvInputError(
                f"Input '{source}' appears to be {format_name}, not a tabular CSV."
            )
    if _looks_like_json_document(text_prefix):
        raise CsvInputError(
            f"Input '{source}' appears to be a JSON document, not a tabular CSV."
        )


def _looks_like_json_document(text: str) -> bool:
    if text.startswith("{"):
        remainder = text[1:].lstrip()
        return not remainder or remainder.startswith(('"', "'", "}"))
    if not text.startswith("["):
        return False
    remainder = text[1:].lstrip()
    return (
        not remainder
        or remainder[0] in '{["\'-]0123456789'
        or remainder.startswith(("true", "false", "null"))
    )


def _validate_data_records(
    rows: tuple[tuple[str, ...], ...],
    description: str,
) -> None:
    if not rows:
        raise CsvInputError(
            f"{description} has a header but no data records to analyze."
        )
    if not any(value.strip() for row in rows for value in row):
        raise CsvInputError(
            f"{description} contains no nonblank data values to analyze."
        )


def _read_headers(reader: csv.reader, source: Path) -> tuple[str, ...]:
    try:
        headers = next(reader)
    except StopIteration as error:
        raise CsvInputError(f"CSV file '{source}' is empty; a header row is required.") from error
    except csv.Error as error:
        raise CsvInputError(
            f"Could not parse the header in '{source}' at line {reader.line_num}: {error}"
        ) from error

    if not headers or all(not header.strip() for header in headers):
        raise CsvInputError(f"CSV file '{source}' has no usable header row.")
    if any(not header.strip() for header in headers):
        raise CsvInputError(f"CSV file '{source}' contains a blank column name.")
    if len(set(headers)) != len(headers):
        raise CsvInputError(f"CSV file '{source}' contains duplicate column names.")
    return tuple(headers)


def _read_rows(
    reader: csv.reader,
    source: Path,
    expected_width: int,
) -> tuple[tuple[str, ...], ...]:
    rows: list[tuple[str, ...]] = []
    try:
        for row in reader:
            if not row:
                continue
            if len(row) != expected_width:
                raise CsvInputError(
                    f"CSV file '{source}' has {len(row)} values at line "
                    f"{reader.line_num}; expected {expected_width}."
                )
            rows.append(tuple(row))
    except csv.Error as error:
        raise CsvInputError(
            f"Could not parse CSV '{source}' at line {reader.line_num}: {error}"
        ) from error
    return tuple(rows)
