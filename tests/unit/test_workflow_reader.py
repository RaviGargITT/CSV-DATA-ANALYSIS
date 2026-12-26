import json

import pytest

from csv_analyzer.domain.workflow import CleanStep, ValidateStep
from csv_analyzer.infrastructure.workflow_reader import (
    WorkflowDefinitionError,
    read_workflow,
)


def test_read_workflow_resolves_input_and_output_paths_relative_to_definition(
    tmp_path,
) -> None:
    definition_path = tmp_path / "workflow.json"
    definition_path.write_text(
        json.dumps(
            {
                "name": "Example",
                "input": "input.csv",
                "steps": [
                    {
                        "type": "clean",
                        "output": "cleaned.csv",
                        "trim_whitespace": True,
                    },
                    {
                        "type": "validate",
                        "required_columns": ["id"],
                    },
                ],
            }
        ),
        encoding="utf-8",
    )

    workflow = read_workflow(definition_path)

    assert workflow.name == "Example"
    assert workflow.input_path == (tmp_path / "input.csv").resolve()
    assert isinstance(workflow.steps[0], CleanStep)
    assert workflow.steps[0].output_path == (tmp_path / "cleaned.csv").resolve()
    assert isinstance(workflow.steps[1], ValidateStep)


@pytest.mark.parametrize(
    "document",
    [
        {"input": "input.csv", "steps": []},
        {"input": "input.csv", "steps": [{"type": "unsupported"}]},
        {
            "input": "input.csv",
            "steps": [{"type": "clean", "output": "out.csv", "trim_whitespace": "yes"}],
        },
        {
            "input": "input.csv",
            "steps": [{"type": "analyze", "unexpected": True}],
        },
    ],
)
def test_read_workflow_rejects_invalid_definitions(tmp_path, document) -> None:
    definition_path = tmp_path / "invalid.json"
    definition_path.write_text(json.dumps(document), encoding="utf-8")

    with pytest.raises(WorkflowDefinitionError):
        read_workflow(definition_path)


def test_read_workflow_reports_invalid_json(tmp_path) -> None:
    definition_path = tmp_path / "invalid.json"
    definition_path.write_text("{", encoding="utf-8")

    with pytest.raises(WorkflowDefinitionError, match="Could not read workflow"):
        read_workflow(definition_path)
