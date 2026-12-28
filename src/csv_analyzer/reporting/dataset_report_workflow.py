from collections import Counter
from pathlib import Path
import uuid

from csv_analyzer.domain.analysis import AnalysisReport, analyze_table
from csv_analyzer.infrastructure.csv_reader import CsvInputError, CsvTable, read_table


def _workflow_execution_id(workflow: dict[str, object] | None) -> str:
    value = workflow.get("execution_id") if workflow else None
    return str(value) if value else str(uuid.uuid4())



def _workflow_steps(workflow: dict[str, object] | None) -> list[dict[str, object]]:
    if workflow is None:
        return []
    steps = workflow.get("steps", [])
    if not isinstance(steps, list):
        return []
    return [
        {
            "number": step.get("number"),
            "operation": step.get("operation"),
            "status": step.get("status"),
            "input_path": step.get("input_path"),
            "output_path": step.get("output_path"),
            "error": step.get("error"),
            "elapsed_seconds": step.get("elapsed_seconds"),
        }
        for step in steps
        if isinstance(step, dict)
    ]



def _transformation_analysis(
    workflow: dict[str, object] | None,
    source: Path,
    final_table: CsvTable,
) -> dict[str, object]:
    if workflow is None:
        return {
            "operations": [],
            "before_after": None,
            "value_differences": [],
            "note": "No workflow execution report was supplied.",
        }
    raw_steps = workflow.get("steps", [])
    clean_steps = [
        step for step in raw_steps
        if isinstance(step, dict)
        and step.get("operation") == "clean"
        and step.get("status") == "success"
    ] if isinstance(raw_steps, list) else []
    operations = []
    for step in clean_steps:
        result = step.get("result")
        operations.append(
            {
                "step_number": step.get("number"),
                "input_path": step.get("input_path"),
                "output_path": step.get("output_path"),
                "summary": result if isinstance(result, dict) else {},
            }
        )

    initial_input = Path(str(workflow.get("input_path", source)))
    before_after = None
    differences: list[dict[str, object]] = []
    if initial_input.is_file() and source.is_file():
        try:
            original = read_table(initial_input)
            original_analysis = analyze_table(original.headers, original.rows)
            final_analysis = analyze_table(final_table.headers, final_table.rows)
            before_after = {
                "before": _quality_snapshot(original_analysis),
                "after": _quality_snapshot(final_analysis),
            }
            differences = _row_differences(original.rows, final_table.rows)
        except CsvInputError:
            before_after = None
    return {
        "operations": operations,
        "before_after": before_after,
        "value_differences": differences,
        "note": (
            "Exact row multiset comparison only. Without a configured stable "
            "key, removed versus modified records cannot be asserted."
        ),
    }



def _row_differences(
    before_rows: tuple[tuple[str, ...], ...],
    after_rows: tuple[tuple[str, ...], ...],
) -> list[dict[str, object]]:
    remaining_after = Counter(after_rows)
    removed: list[dict[str, object]] = []
    for row_number, row in enumerate(before_rows, start=1):
        if remaining_after[row]:
            remaining_after[row] -= 1
        else:
            removed.append(
                {
                    "change_type": "removed_or_modified",
                    "row_number": row_number,
                    "values": list(row),
                    "note": (
                        "No stable record key was configured, so an unmatched "
                        "source row cannot be classified as removed versus modified."
                    ),
                }
            )

    remaining_before = Counter(before_rows)
    added: list[dict[str, object]] = []
    for row_number, row in enumerate(after_rows, start=1):
        if remaining_before[row]:
            remaining_before[row] -= 1
        else:
            added.append(
                {
                    "change_type": "added_or_modified",
                    "row_number": row_number,
                    "values": list(row),
                    "note": (
                        "No stable record key was configured, so an unmatched "
                        "output row cannot be classified as added versus modified."
                    ),
                }
            )
    return [*removed, *added]



def _quality_snapshot(analysis: AnalysisReport) -> dict[str, object]:
    return {
        "row_count": analysis.row_count,
        "column_count": analysis.column_count,
        "duplicate_row_count": analysis.duplicate_row_count,
        "completeness": analysis.quality.completeness_score,
        "row_uniqueness": analysis.quality.row_uniqueness_score,
        "score": analysis.quality.score,
        "methodology": analysis.quality.formula,
    }

