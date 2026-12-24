from pathlib import Path

from csv_analyzer.domain.analysis import AnalysisReport, analyze_table
from csv_analyzer.infrastructure.csv_reader import read_csv


def analyze_csv(path: str | Path) -> AnalysisReport:
    table = read_csv(path)
    return analyze_table(table.headers, table.rows)
