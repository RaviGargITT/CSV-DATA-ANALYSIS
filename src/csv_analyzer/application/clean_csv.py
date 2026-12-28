from pathlib import Path

from csv_analyzer.application.access_control import run_authorized
from csv_analyzer.domain.access_control import ProtectedAction, UserSession
from csv_analyzer.domain.cleaning import (
    CleaningOptions,
    CleaningSummary,
    CsvCleaningError,
    clean_table,
)
from csv_analyzer.infrastructure.csv_reader import CsvInputError, CsvTable, read_table
from csv_analyzer.infrastructure.csv_writer import CsvOutputError, write_csv
from csv_analyzer.infrastructure.security_repository import SecurityRepository


def clean_csv(
    input_path: str | Path,
    output_path: str | Path,
    options: CleaningOptions,
    session: UserSession,
    security: SecurityRepository,
) -> CleaningSummary:
    return run_authorized(
        security,
        session,
        ProtectedAction.CLEAN,
        lambda: _clean_csv(input_path, output_path, options),
        (CsvInputError, CsvCleaningError, CsvOutputError),
    )


def _clean_csv(
    input_path: str | Path,
    output_path: str | Path,
    options: CleaningOptions,
) -> CleaningSummary:
    source = Path(input_path)
    destination = Path(output_path)
    if source.resolve() == destination.resolve():
        raise CsvOutputError("Output path must be different from the source input path.")

    source_table = read_table(source)
    cleaned_table = clean_table(source_table.headers, source_table.rows, options)
    write_csv(
        destination,
        CsvTable(headers=cleaned_table.headers, rows=cleaned_table.rows),
    )

    return CleaningSummary(
        output_path=str(destination),
        input_row_count=len(source_table.rows),
        output_row_count=len(cleaned_table.rows),
        input_column_count=len(source_table.headers),
        output_column_count=len(cleaned_table.headers),
        removed_empty_rows=cleaned_table.removed_empty_rows,
        removed_duplicate_rows=cleaned_table.removed_duplicate_rows,
    )
