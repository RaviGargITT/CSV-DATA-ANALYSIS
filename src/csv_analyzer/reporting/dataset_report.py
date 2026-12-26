import csv
import html
import json
import math
import os
import shutil
import statistics
import sys
import tempfile
import time
import uuid
from collections import Counter
from datetime import date, datetime
from itertools import combinations
from pathlib import Path
from typing import Any

from csv_analyzer.domain.analysis import AnalysisReport, analyze_table
from csv_analyzer.domain.profile import ColumnProfile, profile_rows
from csv_analyzer.domain.validation import ValidationReport, validate_table
from csv_analyzer.infrastructure.csv_reader import CsvInputError, CsvTable, read_csv


class DatasetReportError(Exception):
    """Raised when a detailed dataset report cannot be built or exported."""


_HTML_ROW_LIMIT = 200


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
        table = read_csv(source)
        analysis = analyze_table(table.headers, table.rows)
        validation = validate_table(
            table.headers,
            table.rows,
            required_columns,
            unique_columns,
        )
        workflow = _read_workflow_report(workflow_report_path)
        execution_id = _workflow_execution_id(workflow)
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
            execution_id,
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
        raise DatasetReportError(f"Could not generate dataset report: {error}") from error
    return report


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
            "duplicate_row_count": analysis.duplicate_row_count,
            "inferred_types": dict(Counter(item["inferred_type"] for item in columns)),
        },
        "columns": list(columns),
        "quality": quality,
        "validation": validation_details,
        "analysis": {
            "correlations": correlations,
            "insights": insights,
        },
        "transformations": transformations,
        "audit_history": list(audit_events),
    }


def _analyze_column(
    index: int,
    profile: ColumnProfile,
    rows: tuple[tuple[str, ...], ...],
) -> dict[str, object]:
    values = tuple(row[index] for row in rows)
    present = tuple(value.strip() for value in values if value.strip())
    frequencies = Counter(present)
    result: dict[str, object] = {
        "name": profile.name,
        "inferred_type": profile.inferred_type,
        "present_count": len(present),
        "present_percentage": _percentage(len(present), len(values)),
        "missing_count": profile.missing_count,
        "missing_percentage": _percentage(profile.missing_count, len(values)),
        "unique_count": len(frequencies),
        "duplicate_value_count": len(present) - len(frequencies),
        "duplicate_value_percentage": _percentage(
            len(present) - len(frequencies),
            len(present),
        ),
        "statistics_status": "not_applicable",
        "statistics_note": "Column is not inferred as a homogeneous numeric/date column.",
        "mode": _modes(frequencies),
        "frequencies": [
            {"value": value, "count": count, "percentage": _percentage(count, len(present))}
            for value, count in sorted(
                frequencies.items(),
                key=lambda item: (-item[1], item[0]),
            )
        ],
        "outliers": [],
    }
    if not present:
        result["statistics_note"] = "No non-missing values are available."
        result["statistics_status"] = "unavailable"
        return result

    date_values = _parse_dates(present)
    if date_values is not None:
        date_set = set(date_values)
        result.update(
            {
                "inferred_type": "date",
                "statistics_status": "available",
                "statistics_note": "ISO-formatted dates; numeric statistics do not apply.",
                "minimum": min(date_values).isoformat(),
                "maximum": max(date_values).isoformat(),
                "date_span_days": (max(date_values) - min(date_values)).days,
                "unique_count": len(date_set),
                "duplicate_value_count": len(present) - len(date_set),
            }
        )
        return result

    numbers = _parse_numbers(
        present,
        preserve_integer=profile.inferred_type == "integer",
    )
    if numbers is not None:
        quartiles = {
            str(percentile): _percentile(numbers, percentile)
            for percentile in (0, 25, 50, 75, 90, 95, 100)
        }
        q1 = _percentile(numbers, 25)
        median = _percentile(numbers, 50)
        q3 = _percentile(numbers, 75)
        try:
            deviation = statistics.pstdev(numbers) if len(numbers) > 1 else None
        except (OverflowError, ValueError):
            deviation = None
        if deviation is not None and not math.isfinite(deviation):
            deviation = None
        try:
            average = statistics.mean(numbers)
        except (OverflowError, ValueError):
            average = None
        if average is not None and not math.isfinite(average):
            average = None
        result.update(
            {
                "inferred_type": profile.inferred_type,
                "statistics_status": "available",
                "statistics_note": (
                    "Standard deviation is population standard deviation (ddof=0). "
                    "Percentiles use linear interpolation. Standard deviation "
                    "is undefined for fewer than two present values."
                ),
                "minimum": min(numbers),
                "maximum": max(numbers),
                "mean": average,
                "median": median,
                "standard_deviation": deviation,
                "percentiles": quartiles,
                "mode": _modes(Counter(numbers)),
                "histogram": _histogram(numbers),
            }
        )
        iqr = q3 - q1
        lower_candidate = q1 - 1.5 * iqr
        upper_candidate = q3 + 1.5 * iqr
        lower_bound = lower_candidate if math.isfinite(lower_candidate) else None
        upper_bound = upper_candidate if math.isfinite(upper_candidate) else None
        outliers = []
        for row_number, raw_value in enumerate(values, start=1):
            if not raw_value.strip():
                continue
            numeric_value = (
                int(raw_value.strip())
                if profile.inferred_type == "integer"
                else float(raw_value.strip())
            )
            if (
                lower_bound is not None and numeric_value < lower_bound
            ) or (
                upper_bound is not None and numeric_value > upper_bound
            ):
                outliers.append(
                    {
                        "row_number": row_number,
                        "value": raw_value,
                        "lower_bound": lower_bound,
                        "upper_bound": upper_bound,
                        "method": "1.5*IQR",
                    }
                )
        result["outliers"] = outliers
        return result

    numeric_count = sum(_is_number(value) for value in present)
    date_count = sum(_parse_date(value) is not None for value in present)
    if numeric_count or date_count:
        result.update(
            {
                "inferred_type": "mixed",
                "statistics_status": "partial",
                "statistics_note": (
                    "Mixed values detected; numeric/date aggregate statistics "
                    "are intentionally not calculated."
                ),
                "numeric_value_count": numeric_count,
                "non_numeric_value_count": len(present) - numeric_count,
            }
        )
    else:
        result.update(
            {
                "inferred_type": "categorical",
                "statistics_status": "available",
                "statistics_note": "Categorical frequency statistics.",
            }
        )
    return result


def _parse_numbers(
    values: tuple[str, ...],
    preserve_integer: bool = False,
) -> tuple[float, ...] | tuple[int, ...] | None:
    parsed: list[float] | list[int] = []
    try:
        for value in values:
            if preserve_integer:
                number = int(value)
                if not math.isfinite(float(number)):
                    return None
            else:
                number = float(value)
                if not math.isfinite(number):
                    return None
            parsed.append(number)
    except ValueError:
        return None
    return tuple(parsed)


def _is_number(value: str) -> bool:
    try:
        return math.isfinite(float(value))
    except ValueError:
        return False


def _parse_date(value: str) -> date | None:
    try:
        return date.fromisoformat(value)
    except ValueError:
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
        except ValueError:
            return None


def _parse_dates(values: tuple[str, ...]) -> tuple[date, ...] | None:
    parsed = tuple(_parse_date(value) for value in values)
    if not all(item is not None for item in parsed):
        return None
    return tuple(item for item in parsed if item is not None)


def _percentile(values: tuple[float, ...], percentile: int) -> float:
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * percentile / 100
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    fraction = position - lower
    return _interpolate(ordered[lower], ordered[upper], fraction)


def _histogram(values: tuple[float, ...], bin_count: int = 10) -> list[dict[str, object]]:
    minimum = min(values)
    maximum = max(values)
    if minimum == maximum:
        return [{"lower": minimum, "upper": maximum, "count": len(values)}]
    scale = max(abs(minimum), abs(maximum))
    scaled_minimum = minimum / scale
    scaled_maximum = maximum / scale
    scaled_span = scaled_maximum - scaled_minimum
    if scaled_span == 0:
        return [{"lower": minimum, "upper": maximum, "count": len(values)}]
    counts = [0] * bin_count
    for value in values:
        position = (value / scale - scaled_minimum) / scaled_span
        bin_index = min(int(position * bin_count), bin_count - 1)
        counts[bin_index] += 1
    return [
        {
            "lower": _interpolate(minimum, maximum, index / bin_count),
            "upper": _interpolate(minimum, maximum, (index + 1) / bin_count),
            "count": count,
        }
        for index, count in enumerate(counts)
    ]


def _interpolate(start: float, end: float, fraction: float) -> float:
    return start * (1 - fraction) + end * fraction


def _modes(frequencies: Counter) -> list[dict[str, object]]:
    if not frequencies:
        return []
    maximum = max(frequencies.values())
    return [
        {"value": value, "count": maximum}
        for value in sorted(value for value, count in frequencies.items() if count == maximum)
    ]


def _percentage(numerator: int, denominator: int) -> float | None:
    if denominator == 0:
        return None
    return numerator * 100 / denominator


def _validation_analysis(
    validation: ValidationReport,
    row_count: int,
    headers: tuple[str, ...],
    required_columns: tuple[str, ...],
    unique_columns: tuple[str, ...],
) -> dict[str, object]:
    findings = [
        {
            "rule_code": finding.rule_code,
            "row_number": finding.row_number,
            "column": finding.column,
            "value": finding.value,
            "reason": finding.reason,
        }
        for finding in validation.findings
    ]
    issue_by_rule = {
        (issue.code, issue.column): issue for issue in validation.issues
    }
    configured_rules = [
        ("missing_values", column) for column in headers
    ]
    configured_rules.extend(
        ("missing_required_column", column) for column in required_columns
    )
    configured_rules.append(("duplicate_rows", None))
    configured_rules.extend(
        (
            "duplicate_values" if column in headers else "unknown_unique_column",
            column,
        )
        for column in unique_columns
    )
    rules = []
    configured_rule_keys = set(configured_rules)
    for rule_code, column in configured_rules:
        issue = issue_by_rule.get((rule_code, column))
        rules.append(
            {
                "rule_code": rule_code,
                "column": column,
                "message": (
                    issue.message
                    if issue
                    else "Rule passed; no matching issue was found."
                ),
                "issue_count": issue.count if issue else 0,
                "issue_percentage_of_rows": (
                    None
                    if rule_code in {"missing_required_column", "unknown_unique_column"}
                    else _percentage(issue.count if issue else 0, row_count)
                ),
                "status": "failed" if issue else "passed",
            }
        )
    for issue in validation.issues:
        if (issue.code, issue.column) not in configured_rule_keys:
            rules.append(
                {
                    "rule_code": issue.code,
                    "column": issue.column,
                    "message": issue.message,
                    "issue_count": issue.count,
                    "issue_percentage_of_rows": _percentage(issue.count, row_count),
                    "status": "failed",
                }
            )
    failed_records = {
        finding["row_number"]
        for finding in findings
        if finding["row_number"] is not None
    }
    passed_records = set(range(1, row_count + 1)) - failed_records
    return {
        "is_valid": validation.is_valid,
        "executed_rules": rules,
        "passed_record_count": len(passed_records),
        "failed_record_count": len(failed_records),
        "passed_record_percentage": _percentage(len(passed_records), row_count),
        "failed_record_percentage": _percentage(len(failed_records), row_count),
        "global_failure_count": sum(
            finding["row_number"] is None for finding in findings
        ),
        "findings": findings,
        "note": (
            "Only the implemented checks ran: missing cells, duplicate rows, "
            "required headers, and configured column uniqueness. An empty "
            "executed_rules list means no issues were found, not that every "
            "possible validation rule was tested."
        ),
    }


def _workflow_validation_details(
    workflow: dict[str, object] | None,
    row_count: int,
    headers: tuple[str, ...],
) -> dict[str, object] | None:
    if workflow is None:
        return None
    raw_steps = workflow.get("steps")
    if not isinstance(raw_steps, list):
        return None
    validation_steps = [
        step for step in raw_steps
        if isinstance(step, dict) and step.get("operation") == "validate"
    ]
    if not validation_steps:
        return None

    executed_rules: list[dict[str, object]] = []
    findings: list[dict[str, object]] = []
    total_records = 0
    failed_records = 0
    global_failure_count = 0
    complete_record_details = True
    for step in validation_steps:
        result = step.get("result")
        if not isinstance(result, dict):
            continue
        step_row_count = result.get("row_count")
        step_headers = result.get("headers")
        if (
            not isinstance(step_row_count, int)
            or step_row_count < 0
            or not isinstance(step_headers, list)
            or not all(isinstance(header, str) for header in step_headers)
        ):
            complete_record_details = False
            step_row_count = row_count
            step_headers = list(headers)
        total_records += step_row_count
        input_path = step.get("input_path")
        issues = result.get("issues", [])
        raw_findings = result.get("findings", [])
        if not isinstance(issues, list):
            issues = []
        if isinstance(raw_findings, list):
            findings.extend(
                {
                    **finding,
                    "workflow_step": step.get("number"),
                    "source_path": input_path,
                }
                for finding in raw_findings
                if isinstance(finding, dict)
            )
            step_failed_rows = {
                finding.get("row_number")
                for finding in raw_findings
                if isinstance(finding, dict)
                and isinstance(finding.get("row_number"), int)
            }
            failed_records += len(step_failed_rows)
            global_failure_count += sum(
                isinstance(finding, dict)
                and finding.get("row_number") is None
                for finding in raw_findings
            )
        elif issues:
            complete_record_details = False
        issue_by_rule: dict[tuple[str, str | None], dict[str, object]] = {
            (str(issue.get("code")), issue.get("column")): issue
            for issue in issues
            if isinstance(issue, dict)
        }
        configured_rules = [
            ("missing_values", column)
            for column in step_headers
        ]
        required_columns = result.get("required_columns", [])
        if isinstance(required_columns, list):
            configured_rules.extend(
                ("missing_required_column", column)
                for column in required_columns
                if isinstance(column, str)
            )
        configured_rules.append(("duplicate_rows", None))
        unique_columns = result.get("unique_columns", [])
        if isinstance(unique_columns, list):
            configured_rules.extend(
                ("duplicate_values", column)
                for column in unique_columns
                if isinstance(column, str)
            )
        configured_rule_keys = set(configured_rules)
        for rule_code, column in configured_rules:
            issue = issue_by_rule.get((rule_code, column))
            count = int(issue.get("count", 1)) if issue else 0
            executed_rules.append(
                {
                    "workflow_step": step.get("number"),
                    "source_path": input_path,
                    "rule_code": rule_code,
                    "column": column,
                    "message": (
                        issue.get("message")
                        if issue
                        else "Rule passed; no matching issue was found."
                    ),
                    "issue_count": count,
                    "issue_percentage_of_rows": (
                        None
                        if rule_code
                        in {"missing_required_column", "unknown_unique_column"}
                        else _percentage(count, step_row_count)
                    ),
                    "status": "failed" if issue else "passed",
                }
            )
        for issue in issues:
            if not isinstance(issue, dict):
                continue
            code = str(issue.get("code"))
            column = issue.get("column")
            if (code, column) not in configured_rule_keys:
                executed_rules.append(
                    {
                        "workflow_step": step.get("number"),
                        "source_path": input_path,
                        "rule_code": code,
                        "column": column,
                        "message": issue.get("message"),
                        "issue_count": issue.get("count", 1),
                        "issue_percentage_of_rows": (
                            None
                            if code in {
                                "missing_required_column",
                                "unknown_unique_column",
                            }
                            else _percentage(
                                int(issue.get("count", 1)),
                                step_row_count,
                            )
                        ),
                        "status": "failed",
                    }
                )

    passed_count = max(0, total_records - failed_records)
    if not complete_record_details:
        passed_count_value = None
        failed_count_value = None
        passed_percentage = None
        failed_percentage = None
    else:
        passed_count_value = passed_count
        failed_count_value = failed_records
        passed_percentage = _percentage(passed_count, total_records)
        failed_percentage = _percentage(failed_records, total_records)
    return {
        "is_valid": not any(rule["status"] == "failed" for rule in executed_rules),
        "executed_rules": executed_rules,
        "passed_record_count": passed_count_value,
        "failed_record_count": failed_count_value,
        "passed_record_percentage": passed_percentage,
        "failed_record_percentage": failed_percentage,
        "global_failure_count": global_failure_count,
        "findings": findings,
        "note": (
            "Includes validation rules executed by the supplied workflow. "
            "Finding row numbers refer to the validation step's source data, "
            "with the header excluded. Record totals are summed per validation "
            "step and are not unique records when multiple steps run."
        ),
    }


def _report_quality(
    analysis: AnalysisReport,
    validation: dict[str, object],
) -> dict[str, object]:
    completeness = analysis.quality.completeness_score
    uniqueness = analysis.quality.row_uniqueness_score
    validity = validation["passed_record_percentage"]
    if analysis.row_count == 0 or completeness is None or uniqueness is None:
        return {
            "score": None,
            "status": "unavailable",
            "completeness": completeness,
            "validity": validity,
            "uniqueness": uniqueness,
            "methodology": (
                "Equal-weight average of completeness, record validity, and "
                "exact-row uniqueness. Score is unavailable with no data rows."
            ),
        }
    if validity is None:
        return {
            "score": None,
            "status": "unavailable",
            "completeness": completeness,
            "validity": None,
            "uniqueness": uniqueness,
            "methodology": (
                "Equal-weight average of completeness, record validity, and "
                "exact-row uniqueness. Score is unavailable because complete "
                "record-level validation details are not present."
            ),
        }
    score = (completeness + (validity if validity is not None else 0) + uniqueness) / 3
    return {
        "score": score,
        "status": "available",
        "completeness": completeness,
        "validity": validity,
        "uniqueness": uniqueness,
        "methodology": (
            "Score = (completeness + validity + uniqueness) / 3. Completeness "
            "is non-missing data cells / all data cells. Validity is records "
            "without a detected row-level finding / all records. Uniqueness "
            "is rows excluding repeated full rows / all rows. Required-header "
            "failures are reported separately because they cannot be assigned "
            "to one row. This is a transparent project metric, not a universal "
            "data-quality standard."
        ),
        "explanation": (
            f"Components: completeness {completeness:.2f}%, "
            f"validity {validity:.2f}%, uniqueness {uniqueness:.2f}%."
        ),
    }


def _correlations(
    headers: tuple[str, ...],
    rows: tuple[tuple[str, ...], ...],
    columns: tuple[dict[str, object], ...],
) -> list[dict[str, object]]:
    numeric_columns = [
        column for column in columns
        if column["statistics_status"] == "available"
        and column["inferred_type"] in {"integer", "number"}
    ]
    result = []
    header_indexes = {name: index for index, name in enumerate(headers)}
    for left, right in combinations(numeric_columns, 2):
        correlation: float | None = None
        status = "undefined"
        paired = tuple(
            (float(row[header_indexes[left["name"]]]), float(row[header_indexes[right["name"]]]))
            for row in rows
            if row[header_indexes[left["name"]]].strip()
            and row[header_indexes[right["name"]]].strip()
        )
        if len(paired) > 1:
            try:
                candidate = statistics.correlation(
                    tuple(pair[0] for pair in paired),
                    tuple(pair[1] for pair in paired),
                )
                if math.isfinite(candidate):
                    correlation = candidate
                    status = "available"
            except (statistics.StatisticsError, OverflowError, ValueError):
                pass
        result.append(
            {
                "left_column": left["name"],
                "right_column": right["name"],
                "pearson_r": correlation,
                "status": status,
                "note": (
                    "Pearson correlation uses paired non-missing rows. "
                    "Undefined for insufficient pairs or constant columns."
                ),
            }
        )
    return result


def _insights(
    columns: tuple[dict[str, object], ...],
    has_validation_issues: bool,
    quality: dict[str, object],
    correlations: list[dict[str, object]],
) -> list[str]:
    insights: list[str] = []
    for column in columns:
        missing_count = column["missing_count"]
        if missing_count:
            insights.append(
                f"'{column['name']}' has {missing_count} missing value(s) "
                f"({column['missing_percentage']:.2f}% of records)."
            )
        outlier_count = len(column["outliers"])
        if outlier_count:
            insights.append(
                f"'{column['name']}' has {outlier_count} IQR outlier(s); "
                "review them before deciding whether to change the data."
            )
        if column["inferred_type"] == "mixed":
            insights.append(
                f"'{column['name']}' contains mixed value types; numeric "
                "summaries were withheld."
            )
    if has_validation_issues:
        insights.append(
            "Validation reported issues; inspect validation_rules.csv and "
            "validation_findings.csv for rule outcomes and affected records."
        )
    if quality["score"] is not None:
        insights.append(
            f"The report quality score is {quality['score']:.2f}/100 using "
            "equal weights for completeness, validity, and row uniqueness."
        )
    for correlation in correlations:
        value = correlation["pearson_r"]
        if value is not None and abs(value) >= 0.7:
            direction = "positive" if value > 0 else "negative"
            insights.append(
                f"'{correlation['left_column']}' and "
                f"'{correlation['right_column']}' have a strong {direction} "
                f"linear association (Pearson r={value:.3f}); this does not "
                "establish causation."
            )
    if not insights:
        insights.append(
            "No missing values, detected validation issues, or IQR outliers "
            "were found by the checks included in this report."
        )
    return insights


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
            original = read_csv(initial_input)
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
        _write_json(staging / "report.json", report)
        _write_markdown(staging / "summary.md", report)
        _write_html(staging / "report.html", report)
        _write_csv_tables(staging, report, table)
        os.rename(staging, destination)
    except (OSError, csv.Error, TypeError, ValueError) as error:
        shutil.rmtree(staging, ignore_errors=True)
        raise DatasetReportError(f"Could not export report bundle: {error}") from error


def _write_json(path: Path, report: dict[str, object]) -> None:
    with path.open("x", encoding="utf-8", newline="") as file:
        json.dump(report, file, ensure_ascii=False, indent=2, allow_nan=False)
        file.write("\n")


def _write_markdown(path: Path, report: dict[str, object]) -> None:
    overview = report["overview"]
    quality = report["quality"]
    lines = [
        f"# Dataset report: {Path(str(report['execution']['source_path'])).name}",
        "",
        f"- Execution ID: `{report['execution']['execution_id']}`",
        f"- Generated: {report['execution']['generated_at']}",
        f"- Source: `{report['execution']['source_path']}`",
        f"- Dimensions: {overview['row_count']} rows × {overview['column_count']} columns",
        f"- Approximate loaded memory: {overview['memory_usage_bytes']} bytes",
        f"- Quality score: {_display(quality['score'])}",
        "",
        "## Quality components",
        "",
        f"- Completeness: {_display(quality['completeness'])}",
        f"- Validity: {_display(quality['validity'])}",
        f"- Uniqueness: {_display(quality['uniqueness'])}",
        f"- Method: {quality['methodology']}",
        "",
        "## Column findings",
        "",
        "| Column | Type | Missing | Unique | Mean | Median | Outliers |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for column in report["columns"]:
        lines.append(
            f"| {_markdown_cell(column['name'])} | {column['inferred_type']} | "
            f"{column['missing_count']} | {column['unique_count']} | "
            f"{_display(column.get('mean'))} | {_display(column.get('median'))} | "
            f"{len(column['outliers'])} |"
        )
    lines.extend(["", "## Insights", ""])
    lines.extend(f"- {insight}" for insight in report["analysis"]["insights"])
    lines.extend(
        [
            "",
            "## Validation",
            "",
            f"- Passed records: {_display(report['validation']['passed_record_count'])}",
            f"- Failed records: {_display(report['validation']['failed_record_count'])}",
            "",
            "| Workflow step | Rule | Column | Status | Issues |",
            "| ---: | --- | --- | --- | ---: |",
        ]
    )
    for rule in report["validation"]["executed_rules"]:
        lines.append(
            f"| {_display(rule.get('workflow_step'))} | "
            f"{_markdown_cell(rule['rule_code'])} | "
            f"{_markdown_cell(_display(rule['column']))} | "
            f"{rule['status']} | {rule['issue_count']} |"
        )
    lines.extend(
        [
            "",
            "Full record findings are in `validation_findings.csv`.",
            "",
            "## Exports",
            "",
            "- Detailed machine-readable report: `report.json`",
            "- Complete column statistics: `columns.csv`",
            "- Complete value frequencies: `frequencies.csv`",
            "- Complete outlier records: `outliers.csv`",
            "- Validation rule outcomes: `validation_rules.csv`",
            "- Complete validation findings: `validation_findings.csv`",
            "- Correlations: `correlations.csv`",
            "- Processing value differences: `value_differences.csv`",
            "- Dataset snapshot: `rows.csv`",
            "",
            "## Processing history",
            "",
            f"- Workflow: {_markdown_cell(_display(report['execution']['workflow_name']))}",
            f"- Status: {_markdown_cell(_display(report['execution']['workflow_status']))}",
            f"- Actor: {_markdown_cell(_display(report['execution']['actor_username']))} "
            f"({_markdown_cell(_display(report['execution']['actor_role']))})",
            f"- Steps: {len(report['execution']['workflow_steps'])}",
            f"- Cleaning operations: {len(report['transformations']['operations'])}",
            f"- Audit events included: {len(report['audit_history'])}",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_html(path: Path, report: dict[str, object]) -> None:
    overview = report["overview"]
    quality = report["quality"]
    nav = (
        '<nav><a href="#overview">Overview</a> · '
        '<a href="#quality">Quality</a> · '
        '<a href="#columns">Columns</a> · '
        '<a href="#validation">Validation</a> · '
        '<a href="#processing">Processing</a> · '
        '<a href="#insights">Insights</a> · '
        '<a href="#exports">Downloads</a></nav>'
    )
    sections = [
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">",
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>Dataset report - {_escape(Path(str(report['execution']['source_path'])).name)}</title>",
        "<style>",
        "body{font:16px/1.5 system-ui,sans-serif;max-width:1200px;margin:auto;padding:1rem;color:#18212b;background:#f7f9fb}",
        "nav{position:sticky;top:0;background:#fff;padding:1rem;border:1px solid #d6dde5;z-index:2}",
        "section{background:#fff;margin:1rem 0;padding:1rem;border:1px solid #d6dde5;border-radius:.5rem;scroll-margin-top:5rem}",
        "table{border-collapse:collapse;width:100%;display:block;overflow-x:auto}th,td{border:1px solid #d6dde5;padding:.45rem;text-align:left;vertical-align:top}th{background:#edf2f7}",
        ".score{font-size:2rem;font-weight:700}.muted{color:#536273}.warn{color:#8a3b00}.bar{height:.65rem;background:#176b87}",
        "code{overflow-wrap:anywhere}pre{white-space:pre-wrap;overflow-wrap:anywhere}",
        "</style></head><body>",
        f"<h1>Dataset report: {_escape(Path(str(report['execution']['source_path'])).name)}</h1>",
        nav,
        '<section id="overview"><h2>Dataset overview</h2>',
        f"<p><b>Execution ID:</b> <code>{_escape(report['execution']['execution_id'])}</code></p>",
        f"<p><b>Source:</b> <code>{_escape(report['execution']['source_path'])}</code></p>",
        f"<p><b>Generated:</b> {_escape(report['execution']['generated_at'])}</p>",
        f"<p>{overview['row_count']} rows × {overview['column_count']} columns; "
        f"approx. {overview['memory_usage_bytes']:,} bytes in memory; "
        f"{overview['data_size_bytes_utf8']:,} UTF-8 data bytes.</p>",
        f"<p class=\"muted\">{_escape(overview['memory_usage_note'])}</p>",
        f"<p>Inferred types: {_escape(json.dumps(overview['inferred_types'], ensure_ascii=False))}</p>",
        "</section>",
        '<section id="quality"><h2>Data quality</h2>',
        f"<p class=\"score\">{_escape(_display(quality['score']))}/100</p>",
        f"<p>Completeness: {_escape(_display(quality['completeness']))}% · "
        f"Validity: {_escape(_display(quality['validity']))}% · "
        f"Uniqueness: {_escape(_display(quality['uniqueness']))}%</p>",
        f"<p>{_escape(quality['methodology'])}</p>",
        f"<p>{_escape(quality.get('explanation', 'Score unavailable for this dataset.'))}</p>",
        "</section>",
        '<section id="columns"><h2>Column analysis</h2>',
        _column_table(report["columns"]),
        _charts_html(report["columns"]),
        "</section>",
        '<section id="validation"><h2>Validation results</h2>',
        f"<p>Passed records: {_escape(_display(report['validation']['passed_record_count']))} "
        f"({_escape(_display(report['validation']['passed_record_percentage']))}%). "
        f"Failed records: {_escape(_display(report['validation']['failed_record_count']))} "
        f"({_escape(_display(report['validation']['failed_record_percentage']))}%).</p>",
        f"<p>{_escape(report['validation']['note'])}</p>",
        _validation_rules_table(report["validation"]["executed_rules"]),
        _validation_table(report["validation"]),
        "</section>",
        '<section id="processing"><h2>Processing history and comparison</h2>',
        _workflow_html(report["execution"]),
        _transformation_html(report["transformations"]),
        "</section>",
        '<section id="insights"><h2>Findings and next steps</h2><ul>',
        "".join(f"<li>{_escape(item)}</li>" for item in report["analysis"]["insights"]),
        "</ul>",
        _correlation_table(report["analysis"]["correlations"]),
        "</section>",
        '<section id="exports"><h2>Complete exports</h2><ul>',
        *[
            f'<li><a href="{name}">{name}</a></li>'
            for name in (
                "summary.md",
                "report.json",
                "columns.csv",
                "frequencies.csv",
                "outliers.csv",
                "validation_findings.csv",
                "validation_rules.csv",
                "correlations.csv",
                "operations.csv",
                "value_differences.csv",
                "audit_history.csv",
                "rows.csv",
            )
        ],
        "</ul><p>Large record-level details are in the downloadable CSV/JSON files.</p></section>",
        "</body></html>",
    ]
    path.write_text("\n".join(sections), encoding="utf-8")


def _column_table(columns: list[dict[str, object]]) -> str:
    headings = (
        "Column", "Type", "Present", "Missing", "Missing %", "Unique",
        "Duplicate values", "Mean", "Median", "Mode", "Std dev", "Min", "Max",
        "P25", "P75", "Outliers",
    )
    rows = []
    for column in columns:
        percentiles = column.get("percentiles", {})
        rows.append(
            "<tr>"
            + "".join(
                f"<td>{_escape(_display(value))}</td>"
                for value in (
                    column["name"],
                    column["inferred_type"],
                    column["present_count"],
                    column["missing_count"],
                    column["missing_percentage"],
                    column["unique_count"],
                    column["duplicate_value_count"],
                    column.get("mean"),
                    column.get("median"),
                    ", ".join(str(item["value"]) for item in column["mode"]),
                    column.get("standard_deviation"),
                    column.get("minimum"),
                    column.get("maximum"),
                    percentiles.get("25"),
                    percentiles.get("75"),
                    len(column["outliers"]),
                )
            )
            + "</tr>"
        )
    return _html_table(headings, rows)


def _validation_table(validation: dict[str, object]) -> str:
    findings = validation["findings"]
    shown = findings[:_HTML_ROW_LIMIT]
    rows = [
        "<tr>"
        + "".join(
            f"<td>{_escape(_display(value))}</td>"
            for value in (
                item["rule_code"],
                item.get("workflow_step"),
                item["row_number"],
                item["column"],
                item["value"],
                item["reason"],
            )
        )
        + "</tr>"
        for item in shown
    ]
    note = ""
    if len(findings) > len(shown):
        note = (
            f"<p>Showing {len(shown)} of {len(findings)} findings here. "
            "Download validation_findings.csv for all details.</p>"
        )
    return note + _html_table(
        ("Rule", "Workflow step", "Data row", "Column", "Value", "Reason"),
        rows,
    )


def _validation_rules_table(rules: list[dict[str, object]]) -> str:
    rows = [
        "<tr>"
        + "".join(
            f"<td>{_escape(_display(rule.get(key)))}</td>"
            for key in (
                "workflow_step",
                "source_path",
                "rule_code",
                "column",
                "status",
                "issue_count",
                "issue_percentage_of_rows",
                "message",
            )
        )
        + "</tr>"
        for rule in rules
    ]
    return "<h3>Executed rule outcomes</h3>" + _html_table(
        (
            "Workflow step",
            "Source",
            "Rule",
            "Column",
            "Status",
            "Issue count",
            "Issue % of rows",
            "Message",
        ),
        rows,
    )


def _workflow_html(execution: dict[str, object]) -> str:
    if not execution["workflow_steps"]:
        return "<p>No workflow execution was supplied.</p>"
    rows = [
        "<tr>"
        + "".join(
            f"<td>{_escape(_display(step.get(key)))}</td>"
            for key in (
                "number",
                "operation",
                "status",
                "input_path",
                "output_path",
                "elapsed_seconds",
                "error",
            )
        )
        + "</tr>"
        for step in execution["workflow_steps"]
    ]
    return (
        f"<p>Workflow status: {_escape(_display(execution['workflow_status']))}; "
        f"actor: {_escape(_display(execution.get('actor_username')))} "
        f"({_escape(_display(execution.get('actor_role')))})</p>"
        + _html_table(
        ("Step", "Operation", "Status", "Input", "Output", "Elapsed seconds", "Error"),
        rows,
        )
    )


def _transformation_html(transformations: dict[str, object]) -> str:
    operations = transformations["operations"]
    if not operations:
        return "<p>No cleaning/transformation history was supplied.</p>"
    return (
        "<h3>Cleaning operations</h3><pre>"
        + _escape(json.dumps(operations, indent=2, ensure_ascii=False))
        + "</pre><h3>Before / after quality</h3><pre>"
        + _escape(json.dumps(transformations["before_after"], indent=2, ensure_ascii=False))
        + "</pre><p>"
        + _escape(transformations["note"])
        + "</p>"
    )


def _correlation_table(correlations: list[dict[str, object]]) -> str:
    rows = [
        "<tr>"
        + "".join(
            f"<td>{_escape(_display(item.get(key)))}</td>"
            for key in ("left_column", "right_column", "pearson_r", "status", "note")
        )
        + "</tr>"
        for item in correlations
    ]
    if not rows:
        return "<p>No numeric column pairs are available for correlation analysis.</p>"
    return "<h3>Numeric relationships</h3>" + _html_table(
        ("Column A", "Column B", "Pearson r", "Status", "Interpretation"),
        rows,
    )


def _html_table(headings: tuple[str, ...], rows: list[str]) -> str:
    header = "<tr>" + "".join(f"<th>{_escape(item)}</th>" for item in headings) + "</tr>"
    if not rows:
        rows = [f'<tr><td colspan="{len(headings)}">No records.</td></tr>']
    return "<table><thead>" + header + "</thead><tbody>" + "".join(rows) + "</tbody></table>"


def _write_csv_tables(
    directory: Path,
    report: dict[str, object],
    table: CsvTable,
) -> None:
    columns = report["columns"]
    _write_csv(
        directory / "columns.csv",
        (
            "column", "type", "present_count", "present_percentage",
            "missing_count", "missing_percentage", "unique_count",
            "duplicate_value_count", "mode", "mean", "median",
            "standard_deviation", "minimum", "maximum", "percentiles",
            "date_span_days", "histogram", "outlier_count", "statistics_status",
            "statistics_note",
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
            )
            for column in columns
        ),
    )
    _write_csv(
        directory / "frequencies.csv",
        ("column", "value", "count", "percentage"),
        (
            (column["name"], item["value"], item["count"], item["percentage"])
            for column in columns
            for item in column["frequencies"]
        ),
    )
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
            for item in report["validation"]["executed_rules"]
        ),
    )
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
            for item in report["validation"]["findings"]
        ),
    )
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
            for item in report["analysis"]["correlations"]
        ),
    )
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
            for operation in report["transformations"]["operations"]
        ),
    )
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
            for item in report["transformations"]["value_differences"]
        ),
    )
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
            for item in report["audit_history"]
        ),
    )
    _write_csv(
        directory / "rows.csv",
        ("data_row_number", *table.headers),
        (
            (row_number, *row)
            for row_number, row in enumerate(table.rows, start=1)
        ),
    )
    _write_charts(directory / "charts", report["columns"])


def _charts_html(columns: list[dict[str, object]]) -> str:
    figures = []
    for index, column in enumerate(columns, start=1):
        if column.get("histogram"):
            label = f"{column['name']} numeric distribution"
            figures.append(
                f'<figure><figcaption>{_escape(label)}</figcaption>'
                f'<img src="charts/column-{index:03d}.svg" '
                f'alt="{_escape(label)}"></figure>'
            )
        elif column["inferred_type"] in {"categorical", "text", "boolean"} and column["frequencies"]:
            label = f"{column['name']} most common values"
            figures.append(
                f'<figure><figcaption>{_escape(label)}</figcaption>'
                f'<img src="charts/column-{index:03d}.svg" '
                f'alt="{_escape(label)}"></figure>'
            )
    return "".join(figures) if figures else "<p>No chartable columns.</p>"


def _write_charts(directory: Path, columns: list[dict[str, object]]) -> None:
    directory.mkdir()
    for index, column in enumerate(columns, start=1):
        if column.get("histogram"):
            svg = _histogram_svg(column)
        elif column["inferred_type"] in {"categorical", "text", "boolean"}:
            svg = _frequency_svg(column)
        else:
            continue
        (directory / f"column-{index:03d}.svg").write_text(svg, encoding="utf-8")


def _frequency_svg(column: dict[str, object]) -> str:
    values = column["frequencies"][:10]
    max_count = max((item["count"] for item in values), default=1)
    svg_rows = []
    for index, item in enumerate(values):
        y = 28 + index * 30
        width = 300 * item["count"] / max_count
        label = html.escape(str(item["value"])[:42], quote=True)
        svg_rows.append(
            f'<text x="8" y="{y + 14}" font-size="12">{label}</text>'
            f'<rect x="320" y="{y}" width="{width:.2f}" height="18" fill="#176b87"/>'
            f'<text x="{325 + width:.2f}" y="{y + 14}" font-size="12">{item["count"]}</text>'
        )
    height = max(50, 38 + len(values) * 30)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" role="img" '
        f'aria-label="{_escape(column["name"])} value frequencies" '
        f'viewBox="0 0 680 {height}" width="680" height="{height}">'
        + "".join(svg_rows)
        + "</svg>"
    )


def _histogram_svg(column: dict[str, object]) -> str:
    bins = column["histogram"]
    maximum_count = max((item["count"] for item in bins), default=1)
    bars = []
    for index, item in enumerate(bins):
        bar_height = 130 * item["count"] / maximum_count if maximum_count else 0
        x = 48 + index * 48
        y = 155 - bar_height
        bars.append(
            f'<rect x="{x}" y="{y:.2f}" width="38" height="{bar_height:.2f}" fill="#176b87"/>'
            f'<text x="{x}" y="174" font-size="9" transform="rotate(35 {x} 174)">'
            f'{_escape(_display(item["lower"]))}</text>'
        )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" role="img" '
        f'aria-label="{_escape(column["name"])} numeric distribution" '
        'viewBox="0 0 560 220" width="560" height="220">'
        '<line x1="42" y1="155" x2="540" y2="155" stroke="#526273"/>'
        + "".join(bars)
        + "</svg>"
    )


def _write_csv(
    path: Path,
    headers: tuple[str, ...],
    rows: Any,
) -> None:
    with path.open("x", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(headers)
        writer.writerows(rows)


def _display(value: object) -> str:
    return "Not available" if value is None else str(value)


def _escape(value: object) -> str:
    return html.escape(_display(value), quote=True)


def _markdown_cell(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")
