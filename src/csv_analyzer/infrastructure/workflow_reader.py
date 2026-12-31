import json
from pathlib import Path
from typing import Any

from csv_analyzer.domain.workflow import (
    AnalyzeStep,
    CleanStep,
    ProfileStep,
    ValidateStep,
    WorkflowDefinition,
    WorkflowStep,
)


class WorkflowDefinitionError(Exception):
    """Raised when a workflow file is unreadable or invalid."""


def read_workflow(path: str | Path) -> WorkflowDefinition:
    definition_path = Path(path).resolve()
    try:
        with definition_path.open("r", encoding="utf-8-sig") as file:
            document = json.load(file)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise WorkflowDefinitionError(
            f"Could not read workflow '{definition_path}': {error}"
        ) from error

    if not isinstance(document, dict):
        raise WorkflowDefinitionError("Workflow document must be a JSON object.")
    _check_keys(document, {"name", "input", "steps"}, "workflow")

    name = document.get("name", definition_path.stem)
    if not isinstance(name, str) or not name.strip():
        raise WorkflowDefinitionError("Workflow 'name' must be a non-empty string.")

    input_name = _required_string(document, "input", "workflow")
    input_path = _resolve_path(definition_path.parent, input_name)

    raw_steps = document.get("steps")
    if not isinstance(raw_steps, list) or not raw_steps:
        raise WorkflowDefinitionError("Workflow 'steps' must be a non-empty array.")

    steps = tuple(
        _parse_step(step, index, definition_path.parent)
        for index, step in enumerate(raw_steps, start=1)
    )
    return WorkflowDefinition(
        name=name.strip(),
        definition_path=definition_path,
        input_path=input_path,
        steps=steps,
    )


def _parse_step(
    raw_step: Any,
    number: int,
    base_path: Path,
) -> WorkflowStep:
    location = f"step {number}"
    if not isinstance(raw_step, dict):
        raise WorkflowDefinitionError(f"Workflow {location} must be a JSON object.")

    operation = raw_step.get("type")
    if not isinstance(operation, str):
        raise WorkflowDefinitionError(f"Workflow {location} requires a string 'type'.")

    if operation == "profile":
        _check_keys(raw_step, {"type"}, location)
        return ProfileStep()
    if operation == "analyze":
        _check_keys(raw_step, {"type"}, location)
        return AnalyzeStep()
    if operation == "validate":
        _check_keys(raw_step, {"type", "required_columns", "unique_columns"}, location)
        return ValidateStep(
            required_columns=_string_list(raw_step, "required_columns", location),
            unique_columns=_string_list(raw_step, "unique_columns", location),
        )
    if operation == "clean":
        allowed_keys = {
            "type",
            "output",
            "trim_whitespace",
            "drop_empty_rows",
            "drop_duplicate_rows",
            "selected_columns",
        }
        _check_keys(raw_step, allowed_keys, location)
        output = _required_string(raw_step, "output", location)
        selected_columns = _string_list(raw_step, "selected_columns", location)
        trim_whitespace = _boolean(raw_step, "trim_whitespace", location)
        drop_empty_rows = _boolean(raw_step, "drop_empty_rows", location)
        drop_duplicate_rows = _boolean(raw_step, "drop_duplicate_rows", location)
        if not any(
            (trim_whitespace, drop_empty_rows, drop_duplicate_rows, selected_columns)
        ):
            raise WorkflowDefinitionError(
                f"Workflow {location} clean step must specify at least one operation."
            )
        return CleanStep(
            output_path=_resolve_path(base_path, output),
            trim_whitespace=trim_whitespace,
            drop_empty_rows=drop_empty_rows,
            drop_duplicate_rows=drop_duplicate_rows,
            selected_columns=selected_columns,
        )

    raise WorkflowDefinitionError(
        f"Workflow {location} has unsupported type '{operation}'."
    )


def _required_string(document: dict[str, Any], key: str, location: str) -> str:
    value = document.get(key)
    if not isinstance(value, str) or not value.strip():
        raise WorkflowDefinitionError(
            f"Workflow {location} requires a non-empty string '{key}'."
        )
    return value.strip()


def _string_list(document: dict[str, Any], key: str, location: str) -> tuple[str, ...]:
    values = document.get(key, [])
    if not isinstance(values, list) or any(
        not isinstance(value, str) or not value.strip() for value in values
    ):
        raise WorkflowDefinitionError(
            f"Workflow {location} '{key}' must be an array of non-empty strings."
        )
    result = tuple(value.strip() for value in values)
    if len(result) != len(set(result)):
        raise WorkflowDefinitionError(
            f"Workflow {location} '{key}' cannot contain duplicate values."
        )
    return result


def _boolean(document: dict[str, Any], key: str, location: str) -> bool:
    value = document.get(key, False)
    if not isinstance(value, bool):
        raise WorkflowDefinitionError(
            f"Workflow {location} '{key}' must be a boolean."
        )
    return value


def _check_keys(
    document: dict[str, Any],
    allowed_keys: set[str],
    location: str,
) -> None:
    unknown_keys = set(document) - allowed_keys
    if unknown_keys:
        names = ", ".join(sorted(unknown_keys))
        raise WorkflowDefinitionError(
            f"Workflow {location} contains unknown field(s): {names}."
        )


def _resolve_path(base_path: Path, path: str) -> Path:
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = base_path / candidate
    return candidate.resolve()
