from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class ProfileStep:
    pass


@dataclass(frozen=True)
class AnalyzeStep:
    pass


@dataclass(frozen=True)
class ValidateStep:
    required_columns: tuple[str, ...] = ()
    unique_columns: tuple[str, ...] = ()


@dataclass(frozen=True)
class CleanStep:
    output_path: Path
    trim_whitespace: bool = False
    drop_empty_rows: bool = False
    drop_duplicate_rows: bool = False
    selected_columns: tuple[str, ...] = ()


WorkflowStep = ProfileStep | AnalyzeStep | ValidateStep | CleanStep


@dataclass(frozen=True)
class WorkflowDefinition:
    name: str
    definition_path: Path
    input_path: Path
    steps: tuple[WorkflowStep, ...]


@dataclass(frozen=True)
class WorkflowStepResult:
    number: int
    operation: str
    input_path: str
    status: str
    result: dict[str, object] | None = None
    output_path: str | None = None
    error: str | None = None
    elapsed_seconds: float = 0.0


@dataclass(frozen=True)
class WorkflowRunReport:
    execution_id: str
    workflow_name: str
    definition_path: str
    input_path: str
    report_path: str
    status: str
    started_at: str
    completed_at: str
    actor_username: str
    actor_role: str
    detailed_report_path: str | None
    steps: tuple[WorkflowStepResult, ...]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)
