from pathlib import Path

from csv_analyzer.application.access_control import run_authorized
from csv_analyzer.domain.access_control import ProtectedAction, UserSession
from csv_analyzer.domain.profile import CsvProfile, profile_rows
from csv_analyzer.infrastructure.csv_reader import CsvInputError, read_table
from csv_analyzer.infrastructure.security_repository import SecurityRepository


def profile_csv(
    path: str | Path,
    session: UserSession,
    security: SecurityRepository,
) -> CsvProfile:
    return run_authorized(
        security,
        session,
        ProtectedAction.PROFILE,
        lambda: _profile_csv(path),
        (CsvInputError,),
    )


def _profile_csv(path: str | Path) -> CsvProfile:
    table = read_table(path)
    return profile_rows(table.headers, table.rows)
