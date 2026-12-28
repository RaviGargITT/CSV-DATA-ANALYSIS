import csv
import json
import os
import shutil
import tempfile
import time
from pathlib import Path

from csv_analyzer.domain.analysis import analyze_table
from csv_analyzer.domain.validation import validate_table
from csv_analyzer.infrastructure.csv_reader import CsvInputError, CsvTable, read_table
from csv_analyzer.reporting.dataset_report_builder import (
    _build_report,
    _read_workflow_report,
)
from csv_analyzer.reporting.dataset_report_csv import _write_csv_tables
from csv_analyzer.reporting.dataset_report_errors import DatasetReportError
from csv_analyzer.reporting.dataset_report_html import _write_html
from csv_analyzer.reporting.dataset_report_markdown import _write_markdown
from csv_analyzer.reporting.dataset_report_pdf import write_pdf_report
from csv_analyzer.reporting.dataset_report_quality import (
    _insights,
    _report_quality,
)
from csv_analyzer.reporting.dataset_report_validation import (
    _workflow_validation_details,
)
from csv_analyzer.reporting.dataset_report_workflow import _workflow_execution_id


def generate_dataset_report(
    csv_path: str | Path,
    output_directory: str | Path,
    required_columns: tuple[str, ...] = (),
    unique_columns: tuple[str, ...] = (),
    workflow_report_path: str | Path | None = None,
    audit_events: tuple[dict[str, object], ...] = (),
) -> dict[str, object]:
    started = time.perf_counter()
    source = Path(csv_path).resolve()
    destination = Path(output_directory).resolve()
    try:
        table = read_table(source)
        analysis = analyze_table(table.headers, table.rows)
        validation = validate_table(
            table.headers,
            table.rows,
            required_columns,
            unique_columns,
        )
        workflow = _read_workflow_report(workflow_report_path)
        report = _build_report(
            source,
            table,
            analysis,
            validation,
            required_columns,
            unique_columns,
            workflow,
            audit_events,
            time.perf_counter() - started,
            _workflow_execution_id(workflow),
        )
        workflow_validation = _workflow_validation_details(
            workflow,
            len(table.rows),
            table.headers,
        )
        if workflow_validation is not None:
            report["validation"] = workflow_validation
            report["quality"] = _report_quality(analysis, workflow_validation)
            report["analysis"]["insights"] = _insights(
                report["columns"],
                not workflow_validation["is_valid"],
                report["quality"],
                report["analysis"]["correlations"],
            )
        report["execution"]["report_directory"] = str(destination)
        _export_bundle(destination, report, table)
    except (CsvInputError, DatasetReportError):
        raise
    except (OSError, ValueError, TypeError, csv.Error) as error:
        raise DatasetReportError(
            f"Could not generate dataset report: {error}"
        ) from error
    return report


def _export_bundle(
    destination: Path,
    report: dict[str, object],
    table: CsvTable,
) -> None:
    if destination.exists():
        raise DatasetReportError(
            f"Report directory already exists: '{destination}'."
        )
    if not destination.parent.is_dir():
        raise DatasetReportError(
            f"Report parent directory does not exist: '{destination.parent}'."
        )
    staging = Path(
        tempfile.mkdtemp(prefix=f".{destination.name}-", dir=destination.parent)
    )
    try:
        display_report = _presentation_report(report)
        _write_json(staging / "report.json", report)
        _write_markdown(staging / "summary.md", display_report)
        _write_html(staging / "report.html", display_report)
        write_pdf_report(staging / "report.pdf", display_report)
        _write_csv_tables(staging, report, table, display_report["columns"])
        os.rename(staging, destination)
    except DatasetReportError:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    except (OSError, csv.Error, TypeError, ValueError) as error:
        shutil.rmtree(staging, ignore_errors=True)
        raise DatasetReportError(f"Could not export report bundle: {error}") from error


def _presentation_report(report: dict[str, object]) -> dict[str, object]:
    presentation = report["presentation"]
    selected_names = set(presentation["detailed_column_names"])
    columns = [
        column for column in report["columns"]
        if column["name"] in selected_names
    ]
    correlations = [
        item
        for item in report["analysis"]["correlations"]
        if item["left_column"] in selected_names
        and item["right_column"] in selected_names
    ]
    analysis = {
        **report["analysis"],
        "correlations": correlations,
        "insights": _insights(
            tuple(columns),
            not report["validation"]["is_valid"],
            report["quality"],
            correlations,
        ),
    }
    return {
        **report,
        "columns": columns,
        "analysis": analysis,
    }


def _write_json(path: Path, report: dict[str, object]) -> None:
    with path.open("x", encoding="utf-8", newline="") as file:
        json.dump(report, file, ensure_ascii=False, indent=2, allow_nan=False)
        file.write("\n")
