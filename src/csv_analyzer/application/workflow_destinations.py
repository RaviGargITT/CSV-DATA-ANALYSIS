from datetime import datetime, timezone
from pathlib import Path

from csv_analyzer.domain.workflow import CleanStep, WorkflowDefinition
from csv_analyzer.reporting.workflow_report import WorkflowReportError


def check_report_destination(
    workflow: WorkflowDefinition,
    destination: Path,
    detailed_destination: Path | None = None,
) -> None:
    if not destination.parent.is_dir():
        raise WorkflowReportError(
            f"Workflow report directory does not exist: '{destination.parent}'."
        )
    if destination.exists():
        raise WorkflowReportError(
            f"Workflow report path already exists: '{destination}'."
        )

    protected_paths = {
        workflow.definition_path,
        workflow.input_path,
        *(step.output_path for step in workflow.steps if isinstance(step, CleanStep)),
    }
    if destination in protected_paths:
        raise WorkflowReportError(
            "Workflow report path must not match the workflow, input, or a clean output path."
        )
    if detailed_destination is None:
        return
    if detailed_destination.exists():
        raise WorkflowReportError(
            f"Detailed report directory already exists: '{detailed_destination}'."
        )
    if not detailed_destination.parent.is_dir():
        raise WorkflowReportError(
            "Detailed report parent directory does not exist: "
            f"'{detailed_destination.parent}'."
        )
    if detailed_destination in {*protected_paths, destination}:
        raise WorkflowReportError(
            "Detailed report directory must not match the workflow, input, "
            "execution report, or a clean output path."
        )


def current_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()
