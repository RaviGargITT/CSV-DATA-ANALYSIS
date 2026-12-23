from pathlib import Path

from csv_analyzer.domain.cleaning import (
    CleaningOptions,
    CleaningSummary,
    clean_table,
)
from csv_analyzer.infrastructure.csv_reader import CsvTable, read_csv
from csv_analyzer.infrastructure.csv_writer import CsvOutputError, write_csv


def clean_csv(
    input_path: str | Path,
    output_path: str | Path,
    options: CleaningOptions,
) -> CleaningSummary:
    source = Path(input_path)
    destination = Path(output_path)
    if source.resolve() == destination.resolve():
        raise CsvOutputError("Output path must be different from the source CSV path.")

    source_table = read_csv(source)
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
