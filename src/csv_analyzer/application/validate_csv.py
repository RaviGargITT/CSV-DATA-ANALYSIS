from pathlib import Path

from csv_analyzer.application.access_control import record_action, require_permission
from csv_analyzer.domain.access_control import ProtectedAction, UserSession
from csv_analyzer.domain.validation import ValidationReport, validate_table
from csv_analyzer.infrastructure.csv_reader import CsvInputError, read_table
from csv_analyzer.infrastructure.security_repository import SecurityRepository


def validate_csv(
    path: str | Path,
    session: UserSession,
    security: SecurityRepository,
    required_columns: tuple[str, ...] = (),
    unique_columns: tuple[str, ...] = (),
) -> ValidationReport:
    principal = require_permission(security, session, ProtectedAction.VALIDATE)
    try:
        table = read_table(path)
        report = validate_table(
            table.headers,
            table.rows,
            required_columns,
            unique_columns,
        )
    except CsvInputError as error:
        record_action(
            security,
            principal,
            ProtectedAction.VALIDATE,
            "failed",
            {"error": str(error)},
        )
        raise
    record_action(
        security,
        principal,
        ProtectedAction.VALIDATE,
        "success" if report.is_valid else "failed",
        {"issue_count": len(report.issues)},
    )
    return report
