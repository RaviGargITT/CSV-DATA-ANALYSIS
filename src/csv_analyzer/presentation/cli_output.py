import json
import sys

from csv_analyzer.domain.analysis import AnalysisReport
from csv_analyzer.domain.cleaning import CleaningSummary
from csv_analyzer.domain.profile import CsvProfile
from csv_analyzer.domain.validation import ValidationReport


class JsonOutputError(Exception):
    """Raised when a command result cannot be represented as strict JSON."""


def _print_json(value: object) -> None:
    try:
        rendered = json.dumps(value, indent=2, allow_nan=False)
    except (TypeError, ValueError) as error:
        raise JsonOutputError(
            f"Could not encode command result as JSON: {error}"
        ) from error
    print(rendered)


def _print_profile(profile: CsvProfile) -> None:
    print(f"Rows: {profile.row_count}")
    print(f"Columns: {profile.column_count}")
    print(f"Duplicate rows: {profile.duplicate_row_count}")
    for column in profile.columns:
        print(
            f"\n{column.name}: {column.inferred_type} "
            f"(missing: {column.missing_count}, distinct: {column.distinct_count})"
        )
        if column.minimum is not None:
            print(
                f"  min: {column.minimum}, max: {column.maximum}, "
                f"mean: {column.mean:.6g}"
            )


def _print_validation_report(report: ValidationReport) -> None:
    if report.is_valid:
        print("Validation passed; no data issues found.")
        return

    print(f"Validation failed with {len(report.issues)} issue(s):")
    for issue in report.issues:
        print(f"- [{issue.code}] {issue.message}")


def _print_cleaning_summary(summary: CleaningSummary) -> None:
    print(f"Cleaned CSV saved to: {summary.output_path}")
    print(f"Rows: {summary.input_row_count} -> {summary.output_row_count}")
    print(
        f"Columns: {summary.input_column_count} -> {summary.output_column_count}"
    )
    print(f"Empty rows removed: {summary.removed_empty_rows}")
    print(f"Duplicate rows removed: {summary.removed_duplicate_rows}")


def _print_analysis(analysis: AnalysisReport) -> None:
    print(f"Rows: {analysis.row_count}")
    print(f"Columns: {analysis.column_count}")
    print(f"Duplicate rows: {analysis.duplicate_row_count}")

    for column in analysis.columns:
        print(
            f"\n{column.name}: {column.inferred_type} "
            f"(present: {column.present_count}, missing: {column.missing_count}, "
            f"distinct: {column.distinct_count})"
        )
        if column.minimum is not None:
            print(
                f"  min: {column.minimum}, max: {column.maximum}, "
                f"mean: {column.mean:.6g}"
            )
            if column.total is not None:
                print(f"  sum: {column.total}")
            if column.total_note is not None:
                print(f"  sum unavailable: {column.total_note}")
        for frequency in column.top_values:
            print(f"  {frequency.value}: {frequency.count}")

    if analysis.quality.score is None:
        print(f"\nData quality: not applicable. {analysis.quality.explanation}")
        return

    print(f"\nData quality score: {analysis.quality.score:.2f}/100")
    print(f"  Completeness: {analysis.quality.completeness_score:.2f}/100")
    print(f"  Row uniqueness: {analysis.quality.row_uniqueness_score:.2f}/100")
    print(f"  Explanation: {analysis.quality.explanation}")
