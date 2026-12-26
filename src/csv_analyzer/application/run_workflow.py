from datetime import datetime, timezone
from dataclasses import replace
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from csv_analyzer.application.access_control import record_action, require_permission
from csv_analyzer.application.analyze_csv import analyze_csv
from csv_analyzer.application.clean_csv import clean_csv
from csv_analyzer.application.profile_csv import profile_csv
from csv_analyzer.application.validate_csv import validate_csv
from csv_analyzer.domain.cleaning import CleaningOptions, CsvCleaningError
from csv_analyzer.application.generate_report import generate_report as create_detailed_report
from csv_analyzer.domain.access_control import (
    AuthorizationError,
    ProtectedAction,
    UserSession,
)
from csv_analyzer.domain.workflow import (
    AnalyzeStep,
    CleanStep,
    ProfileStep,
    ValidateStep,
    WorkflowDefinition,
    WorkflowRunReport,
    WorkflowStep,
    WorkflowStepResult,
)
from csv_analyzer.infrastructure.csv_reader import CsvInputError
from csv_analyzer.infrastructure.csv_writer import CsvOutputError
from csv_analyzer.infrastructure.workflow_reader import (
    WorkflowDefinitionError,
    read_workflow,
)
from csv_analyzer.infrastructure.security_repository import SecurityRepository
from csv_analyzer.reporting.workflow_report import (
    WorkflowReportError,
    write_workflow_report,
)


def run_workflow(
    definition_path: str | Path,
    report_path: str | Path,
    session: UserSession,
    security: SecurityRepository,
    detailed_report_directory: str | Path | None = None,
) -> WorkflowRunReport:
    principal = require_permission(security, session, ProtectedAction.RUN_WORKFLOW)
    try:
        workflow = read_workflow(definition_path)
        destination = Path(report_path).resolve()
        detailed_destination = (
            Path(detailed_report_directory).resolve()
            if detailed_report_directory is not None
            else None
        )
        _check_report_destination(
            workflow,
            destination,
            detailed_destination,
        )
    except (WorkflowDefinitionError, WorkflowReportError) as error:
        record_action(
            security,
            principal,
            ProtectedAction.RUN_WORKFLOW,
            "failed",
            {"error": str(error)},
        )
        raise

    started_at = _current_timestamp()
    execution_id = str(uuid4())
    step_results: list[WorkflowStepResult] = []
    current_input = workflow.input_path
    run_status = "success"

    for number, step in enumerate(workflow.steps, start=1):
        step_started = perf_counter()
        try:
            step_result = _run_step(
                number,
                step,
                current_input,
                session,
                security,
            )
        except (
            AuthorizationError,
            CsvInputError,
            CsvCleaningError,
            CsvOutputError,
        ) as error:
            step_results.append(
                WorkflowStepResult(
                    number=number,
                    operation=_operation_name(step),
                    input_path=str(current_input),
                    status="failed",
                    error=str(error),
                    elapsed_seconds=perf_counter() - step_started,
                )
            )
            run_status = "failed"
            break

        step_results.append(
            replace(step_result, elapsed_seconds=perf_counter() - step_started)
        )
        if step_result.status == "failed":
            run_status = "failed"
            break
        if step_result.output_path is not None:
            current_input = Path(step_result.output_path)

    report = WorkflowRunReport(
        execution_id=execution_id,
        workflow_name=workflow.name,
        definition_path=str(workflow.definition_path),
        input_path=str(workflow.input_path),
        report_path=str(destination),
        status=run_status,
        started_at=started_at,
        completed_at=_current_timestamp(),
        actor_username=principal.username,
        actor_role=principal.role.value,
        detailed_report_path=(
            str(Path(detailed_report_directory).resolve())
            if detailed_report_directory is not None
            else None
        ),
        steps=tuple(step_results),
    )
    try:
        write_workflow_report(destination, report)
    except WorkflowReportError as error:
        record_action(
            security,
            principal,
            ProtectedAction.RUN_WORKFLOW,
            "failed",
            {"error": str(error)},
        )
        raise
    record_action(
        security,
        principal,
        ProtectedAction.RUN_WORKFLOW,
        "success" if run_status == "success" else "failed",
        {
            "execution_id": execution_id,
            "status": run_status,
            "step_count": len(step_results),
        },
    )
    if detailed_report_directory is not None:
        create_detailed_report(
            current_input,
            detailed_report_directory,
            session,
            security,
            workflow_report_path=destination,
        )
    return report


def _run_step(
    number: int,
    step: WorkflowStep,
    input_path: Path,
    session: UserSession,
    security: SecurityRepository,
) -> WorkflowStepResult:
    if isinstance(step, ProfileStep):
        result = profile_csv(input_path, session, security).to_dict()
        return _successful_step(number, "profile", input_path, result)
    if isinstance(step, AnalyzeStep):
        result = analyze_csv(input_path, session, security).to_dict()
        return _successful_step(number, "analyze", input_path, result)
    if isinstance(step, ValidateStep):
        report = validate_csv(
            input_path,
            session,
            security,
            required_columns=step.required_columns,
            unique_columns=step.unique_columns,
        )
        is_valid = report.is_valid
        error = None if is_valid else f"Validation found {len(report.issues)} issue(s)."
        result = report.to_dict(include_findings=True)
        result["required_columns"] = list(step.required_columns)
        result["unique_columns"] = list(step.unique_columns)
        return WorkflowStepResult(
            number=number,
            operation="validate",
            input_path=str(input_path),
            status="success" if is_valid else "failed",
            result=result,
            error=error,
        )
    if isinstance(step, CleanStep):
        summary = clean_csv(
            input_path,
            step.output_path,
            CleaningOptions(
                trim_whitespace=step.trim_whitespace,
                drop_empty_rows=step.drop_empty_rows,
                drop_duplicate_rows=step.drop_duplicate_rows,
                selected_columns=step.selected_columns,
            ),
            session,
            security,
        )
        return WorkflowStepResult(
            number=number,
            operation="clean",
            input_path=str(input_path),
            status="success",
            output_path=summary.output_path,
            result=summary.to_dict(),
        )
    raise TypeError(f"Unsupported workflow step: {type(step).__name__}")


def _successful_step(
    number: int,
    operation: str,
    input_path: Path,
    result: dict[str, object],
) -> WorkflowStepResult:
    return WorkflowStepResult(
        number=number,
        operation=operation,
        input_path=str(input_path),
        status="success",
        result=result,
    )


def _operation_name(step: WorkflowStep) -> str:
    if isinstance(step, ProfileStep):
        return "profile"
    if isinstance(step, AnalyzeStep):
        return "analyze"
    if isinstance(step, ValidateStep):
        return "validate"
    if isinstance(step, CleanStep):
        return "clean"
    raise TypeError(f"Unsupported workflow step: {type(step).__name__}")


def _check_report_destination(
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


def _current_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()
