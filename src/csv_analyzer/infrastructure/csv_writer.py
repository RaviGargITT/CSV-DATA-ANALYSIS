import csv
from pathlib import Path

from csv_analyzer.infrastructure.csv_reader import CsvTable


class CsvOutputError(Exception):
    """Raised when a CSV output cannot be written safely."""


def write_csv(path: str | Path, table: CsvTable) -> None:
    destination = Path(path)
    output_created = False

    try:
        with destination.open("x", encoding="utf-8", newline="") as file:
            output_created = True
            writer = csv.writer(file)
            writer.writerow(table.headers)
            writer.writerows(table.rows)
    except (OSError, csv.Error) as error:
        if output_created:
            try:
                destination.unlink(missing_ok=True)
            except OSError as cleanup_error:
                raise CsvOutputError(
                    f"Could not write CSV '{destination}': {error}. "
                    f"Could not remove partial output: {cleanup_error}"
                ) from error
        raise CsvOutputError(f"Could not write CSV '{destination}': {error}") from error
