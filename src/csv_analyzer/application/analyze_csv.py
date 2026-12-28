from pathlib import Path

from csv_analyzer.application.access_control import run_authorized
from csv_analyzer.domain.access_control import ProtectedAction, UserSession
from csv_analyzer.domain.analysis import AnalysisReport, analyze_table
from csv_analyzer.infrastructure.csv_reader import CsvInputError, read_table
from csv_analyzer.infrastructure.security_repository import SecurityRepository


def analyze_csv(
    path: str | Path,
    session: UserSession,
    security: SecurityRepository,
) -> AnalysisReport:
    return run_authorized(
        security,
        session,
        ProtectedAction.ANALYZE,
        lambda: _analyze_csv(path),
        (CsvInputError,),
    )


def _analyze_csv(path: str | Path) -> AnalysisReport:
    table = read_table(path)
    return analyze_table(table.headers, table.rows)
