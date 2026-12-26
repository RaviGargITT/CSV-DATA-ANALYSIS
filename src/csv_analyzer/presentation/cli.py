import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from csv_analyzer.application.clean_csv import clean_csv
from csv_analyzer.application.analyze_csv import analyze_csv
from csv_analyzer.application.run_workflow import run_workflow
from csv_analyzer.application.validate_csv import validate_csv
from csv_analyzer.application.profile_csv import profile_csv
from csv_analyzer.domain.analysis import AnalysisReport
from csv_analyzer.domain.cleaning import CleaningOptions, CleaningSummary, CsvCleaningError
from csv_analyzer.domain.profile import CsvProfile
from csv_analyzer.domain.validation import ValidationReport
from csv_analyzer.infrastructure.csv_reader import CsvInputError
from csv_analyzer.infrastructure.csv_writer import CsvOutputError
from csv_analyzer.infrastructure.workflow_reader import WorkflowDefinitionError
from csv_analyzer.reporting.workflow_report import WorkflowReportError


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="csv-analyzer",
        description="Inspect and profile a CSV file.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    profile_command = commands.add_parser("profile", help="Profile a CSV file.")
    profile_command.add_argument("csv_path", type=Path, help="Path to the CSV file.")
    profile_command.add_argument(
        "--json",
        action="store_true",
        help="Write the profile as JSON.",
    )
    analyze_command = commands.add_parser(
        "analyze",
        help="Summarize columns and assess data quality.",
    )
    analyze_command.add_argument("csv_path", type=Path, help="Path to the CSV file.")
    analyze_command.add_argument(
        "--json",
        action="store_true",
        help="Write the analysis report as JSON.",
    )
    validate_command = commands.add_parser(
        "validate",
        help="Check a CSV file for common data issues.",
    )
    validate_command.add_argument("csv_path", type=Path, help="Path to the CSV file.")
    validate_command.add_argument(
        "--required-column",
        action="append",
        default=[],
        metavar="NAME",
        help="Require a column in the header; may be supplied more than once.",
    )
    validate_command.add_argument(
        "--unique-column",
        action="append",
        default=[],
        metavar="NAME",
        help="Require non-empty values in a column to be unique; repeatable.",
    )
    validate_command.add_argument(
        "--json",
        action="store_true",
        help="Write the validation report as JSON.",
    )
    clean_command = commands.add_parser(
        "clean",
        help="Clean or transform a CSV into a new output file.",
    )
    clean_command.add_argument("csv_path", type=Path, help="Source CSV file.")
    clean_command.add_argument(
        "--output",
        required=True,
        type=Path,
        help="Destination CSV path; existing files are never overwritten.",
    )
    clean_command.add_argument(
        "--trim-whitespace",
        action="store_true",
        help="Remove leading and trailing whitespace from cell values.",
    )
    clean_command.add_argument(
        "--drop-empty-rows",
        action="store_true",
        help="Remove rows where all selected cell values are blank.",
    )
    clean_command.add_argument(
        "--drop-duplicate-rows",
        action="store_true",
        help="Keep only the first occurrence of each identical output row.",
    )
    clean_command.add_argument(
        "--select-column",
        action="append",
        default=[],
        metavar="NAME",
        help="Keep this column; repeat to select multiple columns in the given order.",
    )
    clean_command.add_argument(
        "--json",
        action="store_true",
        help="Write the cleaning summary as JSON.",
    )
    workflow_command = commands.add_parser(
        "run",
        help="Run a JSON workflow and save its execution report.",
    )
    workflow_command.add_argument(
        "workflow_path",
        type=Path,
        help="Path to a JSON workflow definition.",
    )
    workflow_command.add_argument(
        "--report",
        required=True,
        type=Path,
        help="Path for a new JSON execution report; existing files are not overwritten.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    arguments = parser.parse_args(argv)
    if arguments.command == "clean" and not any(
        (
            arguments.trim_whitespace,
            arguments.drop_empty_rows,
            arguments.drop_duplicate_rows,
            arguments.select_column,
        )
    ):
        parser.error(
            "clean requires at least one operation: --trim-whitespace, "
            "--drop-empty-rows, --drop-duplicate-rows, or --select-column."
        )

    if arguments.command == "run":
        try:
            report = run_workflow(arguments.workflow_path, arguments.report)
        except (WorkflowDefinitionError, WorkflowReportError) as error:
            print(f"Error: {error}", file=sys.stderr)
            return 2
        print(f"Workflow '{report.workflow_name}' {report.status}.")
        print(f"Execution report: {report.report_path}")
        return 0 if report.status == "success" else 1

    try:
        if arguments.command == "profile":
            profile = profile_csv(arguments.csv_path)
            if arguments.json:
                print(json.dumps(profile.to_dict(), indent=2))
            else:
                _print_profile(profile)
            return 0

        if arguments.command == "analyze":
            analysis = analyze_csv(arguments.csv_path)
            if arguments.json:
                print(json.dumps(analysis.to_dict(), indent=2))
            else:
                _print_analysis(analysis)
            return 0

        if arguments.command == "clean":
            summary = clean_csv(
                arguments.csv_path,
                arguments.output,
                CleaningOptions(
                    trim_whitespace=arguments.trim_whitespace,
                    drop_empty_rows=arguments.drop_empty_rows,
                    drop_duplicate_rows=arguments.drop_duplicate_rows,
                    selected_columns=tuple(arguments.select_column),
                ),
            )
            if arguments.json:
                print(json.dumps(summary.to_dict(), indent=2))
            else:
                _print_cleaning_summary(summary)
            return 0

        report = validate_csv(
            arguments.csv_path,
            required_columns=tuple(arguments.required_column),
            unique_columns=tuple(arguments.unique_column),
        )
    except (CsvInputError, CsvCleaningError, CsvOutputError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2

    if arguments.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        _print_validation_report(report)
    return 0 if report.is_valid else 1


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
        if column.total is not None:
            print(
                f"  min: {column.minimum}, max: {column.maximum}, "
                f"sum: {column.total}, mean: {column.mean:.6g}"
            )
        for frequency in column.top_values:
            print(f"  {frequency.value}: {frequency.count}")

    if analysis.quality.score is None:
        print(f"\nData quality: not applicable. {analysis.quality.explanation}")
        return

    print(f"\nData quality score: {analysis.quality.score:.2f}/100")
    print(f"  Completeness: {analysis.quality.completeness_score:.2f}/100")
    print(f"  Row uniqueness: {analysis.quality.row_uniqueness_score:.2f}/100")
    print(f"  Explanation: {analysis.quality.explanation}")
