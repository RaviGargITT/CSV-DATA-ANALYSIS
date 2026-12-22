from pathlib import Path

from csv_analyzer.domain.profile import CsvProfile, profile_rows
from csv_analyzer.infrastructure.csv_reader import read_csv


def profile_csv(path: str | Path) -> CsvProfile:
    table = read_csv(path)
    return profile_rows(table.headers, table.rows)
