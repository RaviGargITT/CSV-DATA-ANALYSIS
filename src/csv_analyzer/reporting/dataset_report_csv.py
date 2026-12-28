import csv
import json
from pathlib import Path
from typing import Iterable, Sequence

from csv_analyzer.infrastructure.csv_reader import CsvTable
from csv_analyzer.reporting.dataset_report_charts import _write_charts


def _write_csv_tables(
    directory: Path,
    report: dict[str, object],
    table: CsvTable,
    display_columns: list[dict[str, object]],
) -> None:
    columns = report["columns"]
    _write_column_statistics(directory, columns)
    _write_frequencies(directory, columns)
    _write_outliers(directory, columns)
    _write_validation_rules(directory, report["validation"]["executed_rules"])
    _write_validation_findings(directory, report["validation"]["findings"])
    _write_correlations(directory, report["analysis"]["correlations"])
    _write_operations(directory, report["transformations"]["operations"])
    _write_value_differences(directory, report["transformations"]["value_differences"])
    _write_audit_history(directory, report["audit_history"])
    _write_dataset_rows(directory, table)
    _write_charts(directory / "charts", display_columns)


def _write_column_statistics(
    directory: Path,
    columns: list[dict[str, object]],
) -> None:
    _write_csv(
        directory / "columns.csv",
        (
            "column", "type", "present_count", "present_percentage",
            "missing_count", "missing_percentage", "unique_count",
            "duplicate_value_count", "mode", "mean", "median",
            "standard_deviation", "minimum", "maximum", "percentiles",
            "date_span_days", "histogram", "outlier_count", "statistics_status",
            "statistics_note", "analysis_role", "analysis_note",
        ),
        (
            (
                column["name"],
                column["inferred_type"],
                column["present_count"],
                column["present_percentage"],
                column["missing_count"],
                column["missing_percentage"],
                column["unique_count"],
                column["duplicate_value_count"],
                json.dumps(column["mode"], ensure_ascii=False),
                column.get("mean"),
                column.get("median"),
                column.get("standard_deviation"),
                column.get("minimum"),
                column.get("maximum"),
                json.dumps(column.get("percentiles", {}), ensure_ascii=False),
                column.get("date_span_days"),
                json.dumps(column.get("histogram", []), ensure_ascii=False),
                len(column["outliers"]),
                column["statistics_status"],
                column["statistics_note"],
                column["analysis_role"],
                column.get("analysis_note"),
            )
            for column in columns
        ),
    )


def _write_frequencies(
    directory: Path,
    columns: list[dict[str, object]],
) -> None:
    _write_csv(
        directory / "frequencies.csv",
        ("column", "value", "count", "percentage"),
        (
            (column["name"], item["value"], item["count"], item["percentage"])
            for column in columns
            for item in column["frequencies"]
        ),
    )


def _write_outliers(
    directory: Path,
    columns: list[dict[str, object]],
) -> None:
    _write_csv(
        directory / "outliers.csv",
        ("column", "data_row_number", "value", "lower_bound", "upper_bound", "method"),
        (
            (
                column["name"],
                item["row_number"],
                item["value"],
                item["lower_bound"],
                item["upper_bound"],
                item["method"],
            )
            for column in columns
            for item in column["outliers"]
        ),
    )


def _write_validation_rules(
    directory: Path,
    rules: list[dict[str, object]],
) -> None:
    _write_csv(
        directory / "validation_rules.csv",
        (
            "workflow_step",
            "source_path",
            "rule_code",
            "column",
            "status",
            "issue_count",
            "issue_percentage_of_rows",
            "message",
        ),
        (
            (
                item.get("workflow_step"),
                item.get("source_path"),
                item["rule_code"],
                item["column"],
                item["status"],
                item["issue_count"],
                item["issue_percentage_of_rows"],
                item["message"],
            )
            for item in rules
        ),
    )


def _write_validation_findings(
    directory: Path,
    findings: list[dict[str, object]],
) -> None:
    _write_csv(
        directory / "validation_findings.csv",
        (
            "rule_code",
            "workflow_step",
            "data_row_number",
            "column",
            "value",
            "reason",
        ),
        (
            (
                item["rule_code"],
                item.get("workflow_step"),
                item["row_number"],
                item["column"],
                item["value"],
                item["reason"],
            )
            for item in findings
        ),
    )


def _write_correlations(
    directory: Path,
    correlations: list[dict[str, object]],
) -> None:
    _write_csv(
        directory / "correlations.csv",
        ("left_column", "right_column", "pearson_r", "status", "note"),
        (
            (
                item["left_column"],
                item["right_column"],
                item["pearson_r"],
                item["status"],
                item["note"],
            )
            for item in correlations
        ),
    )


def _write_operations(
    directory: Path,
    operations: list[dict[str, object]],
) -> None:
    _write_csv(
        directory / "operations.csv",
        ("step_number", "input_path", "output_path", "summary_json"),
        (
            (
                operation["step_number"],
                operation["input_path"],
                operation["output_path"],
                json.dumps(operation["summary"], ensure_ascii=False),
            )
            for operation in operations
        ),
    )


def _write_value_differences(
    directory: Path,
    differences: list[dict[str, object]],
) -> None:
    _write_csv(
        directory / "value_differences.csv",
        ("change_type", "row_number", "values_json", "note"),
        (
            (
                item["change_type"],
                item["row_number"],
                json.dumps(item["values"], ensure_ascii=False),
                item["note"],
            )
            for item in differences
        ),
    )


def _write_audit_history(
    directory: Path,
    events: list[dict[str, object]],
) -> None:
    _write_csv(
        directory / "audit_history.csv",
        ("event_id", "occurred_at", "username", "role", "action", "outcome", "details_json"),
        (
            (
                item.get("event_id"),
                item.get("occurred_at"),
                item.get("username"),
                item.get("role"),
                item.get("action"),
                item.get("outcome"),
                json.dumps(item.get("details", {}), ensure_ascii=False),
            )
            for item in events
        ),
    )


def _write_dataset_rows(directory: Path, table: CsvTable) -> None:
    _write_csv(
        directory / "rows.csv",
        ("data_row_number", *table.headers),
        (
            (row_number, *row)
            for row_number, row in enumerate(table.rows, start=1)
        ),
    )



def _write_csv(
    path: Path,
    headers: tuple[str, ...],
    rows: Iterable[Sequence[object]],
) -> None:
    with path.open("x", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(headers)
        writer.writerows(rows)

