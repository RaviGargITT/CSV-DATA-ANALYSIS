import json
from pathlib import Path

from csv_analyzer.domain.workflow import WorkflowRunReport


class WorkflowReportError(Exception):
    """Raised when a workflow report cannot be written safely."""


def write_workflow_report(path: str | Path, report: WorkflowRunReport) -> None:
    destination = Path(path)
    report_created = False
    try:
        with destination.open("x", encoding="utf-8", newline="") as file:
            report_created = True
            json.dump(
                report.to_dict(),
                file,
                indent=2,
                ensure_ascii=False,
                allow_nan=False,
            )
            file.write("\n")
    except (OSError, TypeError, ValueError) as error:
        if report_created:
            try:
                destination.unlink(missing_ok=True)
            except OSError as cleanup_error:
                raise WorkflowReportError(
                    f"Could not write workflow report '{destination}': {error}. "
                    f"Could not remove partial report: {cleanup_error}"
                ) from error
        raise WorkflowReportError(
            f"Could not write workflow report '{destination}': {error}"
        ) from error
