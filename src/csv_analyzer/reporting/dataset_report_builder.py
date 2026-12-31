import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

from csv_analyzer.domain.analysis import AnalysisReport
from csv_analyzer.domain.profile import profile_rows
from csv_analyzer.domain.validation import ValidationReport
from csv_analyzer.infrastructure.csv_reader import CsvTable
from csv_analyzer.reporting.dataset_report_errors import DatasetReportError
from csv_analyzer.reporting.dataset_report_quality import (
    _correlations,
    _insights,
    _report_quality,
)
from csv_analyzer.reporting.dataset_report_selection import (
    DETAILED_COLUMN_LIMIT,
    select_detailed_columns,
    selection_note,
)
from csv_analyzer.reporting.dataset_report_stats import _analyze_column
from csv_analyzer.reporting.dataset_report_validation import _validation_analysis
from csv_analyzer.reporting.dataset_report_workflow import (
    _transformation_analysis,
    _workflow_steps,
)


def _read_workflow_report(path: str | Path | None) -> dict[str, object] | None:
    if path is None:
        return None
    source = Path(path)
    try:
        with source.open("r", encoding="utf-8-sig") as file:
            report = json.load(file)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise DatasetReportError(
            f"Could not read workflow report '{source}': {error}"
        ) from error
    if not isinstance(report, dict):
        raise DatasetReportError("Workflow report must contain a JSON object.")
    return report
def _build_report(
    source: Path,
    table: CsvTable,
    analysis: AnalysisReport,
    validation: ValidationReport,
    required_columns: tuple[str, ...],
    unique_columns: tuple[str, ...],
    workflow: dict[str, object] | None,
    audit_events: tuple[dict[str, object], ...],
    generation_seconds: float,
    execution_id: str,
) -> dict[str, object]:
    profiles = profile_rows(table.headers, table.rows).columns
    columns = tuple(
        _analyze_column(index, profile, table.rows)
        for index, profile in enumerate(profiles)
    )
    cell_bytes = sum(
        sys.getsizeof(value)
        for row in table.rows
        for value in row
    ) + sum(sys.getsizeof(header) for header in table.headers)
    python_memory = (
        sys.getsizeof(table)
        + sys.getsizeof(table.headers)
        + sys.getsizeof(table.rows)
        + cell_bytes
        + sum(sys.getsizeof(row) for row in table.rows)
    )
    validation_details = _validation_analysis(
        validation,
        len(table.rows),
        table.headers,
        required_columns,
        unique_columns,
    )
    quality = _report_quality(analysis, validation_details)
    correlations = _correlations(table.headers, table.rows, columns)
    insights = _insights(columns, not validation.is_valid, quality, correlations)
    detailed_columns = select_detailed_columns(columns, len(table.rows))
    transformations = _transformation_analysis(workflow, source, table)
    execution = {
        "execution_id": execution_id,
        "generated_at": datetime.now().astimezone().isoformat(),
        "source_path": str(source),
        "workflow_status": workflow.get("status") if workflow else "not_provided",
        "workflow_name": workflow.get("workflow_name") if workflow else None,
        "actor_username": workflow.get("actor_username") if workflow else None,
        "actor_role": workflow.get("actor_role") if workflow else None,
        "workflow_started_at": workflow.get("started_at") if workflow else None,
        "workflow_completed_at": workflow.get("completed_at") if workflow else None,
        "report_generation_seconds": generation_seconds,
        "report_directory": None,
        "workflow_steps": _workflow_steps(workflow),
    }
    return {
        "execution": execution,
        "overview": {
            "row_count": len(table.rows),
            "column_count": len(table.headers),
            "headers": list(table.headers),
            "memory_usage_bytes": python_memory,
            "memory_usage_note": (
                "Approximate Python in-memory size of the loaded table, its "
                "containers, and cell strings; excludes interpreter allocator "
                "overhead and temporary analysis structures."
            ),
            "data_size_bytes_utf8": sum(
                len(value.encode("utf-8"))
                for row in table.rows
                for value in row
            ),
            "rows_with_missing_cells": sum(
                any(not value.strip() for value in row) for row in table.rows
            ),
            "missing_cell_count": sum(
                column["missing_count"] for column in columns
            ),
            "duplicate_row_count": analysis.duplicate_row_count,
            "inferred_types": dict(Counter(item["inferred_type"] for item in columns)),
        },
        "columns": list(columns),
        "presentation": {
            "detailed_column_limit": DETAILED_COLUMN_LIMIT,
            "detailed_column_count": len(detailed_columns),
            "detailed_column_names": [
                column["name"] for column in detailed_columns
            ],
            "column_selection_note": selection_note(
                len(detailed_columns),
                len(columns),
            ),
        },
        "quality": quality,
        "validation": validation_details,
        "analysis": {
            "correlations": correlations,
            "insights": insights,
        },
        "transformations": transformations,
        "audit_history": list(audit_events),
    }
