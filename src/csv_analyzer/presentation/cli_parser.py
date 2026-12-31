import argparse
from pathlib import Path

from csv_analyzer.domain.access_control import UserRole


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="csv-analyzer",
        description="Inspect, validate, clean, analyze, and report on CSV/XLSX data.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser(
        "setup",
        help="Create the first local Maintainer account.",
    )
    user_command = commands.add_parser("user", help="Manage local accounts.")
    user_actions = user_command.add_subparsers(dest="user_action", required=True)
    add_user_command = user_actions.add_parser("add", help="Create an account.")
    add_user_command.add_argument("username", help="New account username.")
    add_user_command.add_argument(
        "--role",
        required=True,
        choices=[role.value for role in UserRole],
        help="Role to assign to the new account.",
    )
    history_command = commands.add_parser(
        "history",
        help="View your own audit history; Reviewers and Maintainers may use --all.",
    )
    history_command.add_argument(
        "--all",
        action="store_true",
        help="View audit history for all users (Reviewer or Maintainer).",
    )
    history_command.add_argument(
        "--limit",
        type=int,
        default=100,
        help="Maximum number of events to display (1-500).",
    )
    history_command.add_argument(
        "--json",
        action="store_true",
        help="Write audit events as JSON.",
    )
    profile_command = commands.add_parser(
        "profile",
        help="Profile a CSV or Excel .xlsx file.",
    )
    profile_command.add_argument(
        "csv_path",
        type=Path,
        help="Path to a .csv or .xlsx file.",
    )
    profile_command.add_argument(
        "--json",
        action="store_true",
        help="Write the profile as JSON.",
    )
    analyze_command = commands.add_parser(
        "analyze",
        help="Summarize columns and assess data quality.",
    )
    analyze_command.add_argument(
        "csv_path",
        type=Path,
        help="Path to a .csv or .xlsx file.",
    )
    analyze_command.add_argument(
        "--json",
        action="store_true",
        help="Write the analysis report as JSON.",
    )
    validate_command = commands.add_parser(
        "validate",
        help="Check a CSV or Excel .xlsx file for common data issues.",
    )
    validate_command.add_argument(
        "csv_path",
        type=Path,
        help="Path to a .csv or .xlsx file.",
    )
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
        help="Clean or transform a CSV/XLSX file into a new CSV.",
    )
    clean_command.add_argument(
        "csv_path",
        type=Path,
        help="Source .csv or .xlsx file.",
    )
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
    workflow_command.add_argument(
        "--detailed-report-dir",
        type=Path,
        help="Also generate a PDF/HTML/Markdown/JSON/CSV report bundle.",
    )
    dataset_report_command = commands.add_parser(
        "report",
        help="Generate detailed PDF, HTML, Markdown, JSON, and CSV reports.",
    )
    dataset_report_command.add_argument(
        "csv_path",
        type=Path,
        help="CSV or Excel .xlsx file to analyze and report.",
    )
    dataset_report_command.add_argument(
        "--output-dir",
        required=True,
        type=Path,
        help="New directory for report files; existing directories are not overwritten.",
    )
    dataset_report_command.add_argument(
        "--required-column",
        action="append",
        default=[],
        metavar="NAME",
        help="Require a column in the input; may be supplied more than once.",
    )
    dataset_report_command.add_argument(
        "--unique-column",
        action="append",
        default=[],
        metavar="NAME",
        help="Require non-empty values in a column to be unique; repeatable.",
    )
    dataset_report_command.add_argument(
        "--workflow-report",
        type=Path,
        help="Include an existing JSON workflow execution report.",
    )
    return parser
