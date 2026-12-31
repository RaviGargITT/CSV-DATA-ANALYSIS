from pathlib import Path

from csv_analyzer.application.access_control import record_action, require_permission
from csv_analyzer.domain.access_control import (
    ProtectedAction,
    UserSession,
    role_allows,
)
from csv_analyzer.infrastructure.csv_reader import CsvInputError
from csv_analyzer.infrastructure.security_repository import (
    SecurityRepository,
    SecurityStoreError,
)
from csv_analyzer.reporting.dataset_report import (
    DatasetReportError,
    generate_dataset_report,
)


def generate_report(
    csv_path: str | Path,
    output_directory: str | Path,
    session: UserSession,
    security: SecurityRepository,
    required_columns: tuple[str, ...] = (),
    unique_columns: tuple[str, ...] = (),
    workflow_report_path: str | Path | None = None,
) -> dict[str, object]:
    principal = require_permission(security, session, ProtectedAction.GENERATE_REPORT)
    audit_events = tuple(
        {
            "event_id": event.event_id,
            "occurred_at": event.occurred_at,
            "username": event.username,
            "role": event.role,
            "action": event.action,
            "outcome": event.outcome,
            "details": event.details,
        }
        for event in security.list_audit_events(
            username=None
            if role_allows(principal.role, ProtectedAction.VIEW_ALL_HISTORY)
            else principal.username,
            limit=500,
        )
    )
    try:
        report = generate_dataset_report(
            csv_path,
            output_directory,
            required_columns,
            unique_columns,
            workflow_report_path,
            audit_events,
        )
    except (CsvInputError, DatasetReportError, SecurityStoreError) as error:
        record_action(
            security,
            principal,
            ProtectedAction.GENERATE_REPORT,
            "failed",
            {"error": str(error)},
        )
        raise
    record_action(
        security,
        principal,
        ProtectedAction.GENERATE_REPORT,
        "success",
        {
            "execution_id": report["execution"]["execution_id"],
            "report_directory": str(Path(output_directory).resolve()),
        },
    )
    return report
