from pathlib import Path

from csv_analyzer.domain.validation import ValidationReport, validate_table
from csv_analyzer.infrastructure.csv_reader import read_csv


def validate_csv(
    path: str | Path,
    required_columns: tuple[str, ...] = (),
    unique_columns: tuple[str, ...] = (),
) -> ValidationReport:
    table = read_csv(path)
    return validate_table(
        table.headers,
        table.rows,
        required_columns,
        unique_columns,
    )
