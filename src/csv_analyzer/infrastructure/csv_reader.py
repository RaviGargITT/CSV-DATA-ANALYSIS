import csv
from dataclasses import dataclass
from pathlib import Path


class CsvInputError(Exception):
    """Raised when a CSV file cannot be read as a consistent table."""


@dataclass(frozen=True)
class CsvTable:
    headers: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]


def read_csv(path: str | Path) -> CsvTable:
    source = Path(path)
    try:
        with source.open("r", encoding="utf-8-sig", newline="") as file:
            reader = csv.reader(file, strict=True)
            headers = _read_headers(reader, source)
            rows = _read_rows(reader, source, len(headers))
    except (OSError, UnicodeDecodeError, csv.Error) as error:
        raise CsvInputError(f"Could not read CSV '{source}': {error}") from error

    return CsvTable(headers=headers, rows=rows)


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
