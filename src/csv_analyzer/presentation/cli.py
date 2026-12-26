import argparse
import getpass
import json
import sys
from pathlib import Path
from typing import Sequence

from csv_analyzer.application.access_control import require_permission
from csv_analyzer.application.analyze_csv import analyze_csv
from csv_analyzer.application.authentication import (
    AccountManagementError,
    authenticate,
    create_user,
    end_session,
    list_history,
    setup_initial_maintainer,
)
from csv_analyzer.application.clean_csv import clean_csv
from csv_analyzer.application.generate_report import generate_report
from csv_analyzer.application.profile_csv import profile_csv
from csv_analyzer.application.run_workflow import run_workflow
from csv_analyzer.application.validate_csv import validate_csv
from csv_analyzer.domain.access_control import (
    AuthenticationError,
    AuthorizationError,
    ProtectedAction,
    UserRole,
    UserSession,
)
from csv_analyzer.domain.analysis import AnalysisReport
from csv_analyzer.domain.cleaning import CleaningOptions, CleaningSummary, CsvCleaningError
from csv_analyzer.domain.profile import CsvProfile
from csv_analyzer.domain.validation import ValidationReport
from csv_analyzer.infrastructure.csv_reader import CsvInputError
from csv_analyzer.infrastructure.security_repository import (
    SecurityRepository,
    SecurityStoreError,
    database_path,
)
from csv_analyzer.infrastructure.csv_writer import CsvOutputError
from csv_analyzer.infrastructure.workflow_reader import WorkflowDefinitionError
from csv_analyzer.reporting.workflow_report import WorkflowReportError
from csv_analyzer.reporting.dataset_report import DatasetReportError


class JsonOutputError(Exception):
    """Raised when a command result cannot be represented as strict JSON."""


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="csv-analyzer",
        description="Inspect, validate, clean, analyze, and report on CSV data.",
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
        help="View your own audit history; Maintainers may use --all.",
    )
    history_command.add_argument(
        "--all",
        action="store_true",
        help="View audit history for all users (Maintainer only).",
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
    workflow_command.add_argument(
        "--detailed-report-dir",
        type=Path,
        help="Also generate a full HTML/Markdown/JSON/CSV report bundle.",
    )
    dataset_report_command = commands.add_parser(
        "report",
        help="Generate a detailed HTML, Markdown, JSON, and CSV report bundle.",
    )
    dataset_report_command.add_argument(
        "csv_path",
        type=Path,
        help="CSV file to analyze and report.",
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
        help="Require a CSV column; may be supplied more than once.",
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


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    arguments = parser.parse_args(argv)
    if arguments.command == "history" and not 1 <= arguments.limit <= 500:
        parser.error("--limit must be between 1 and 500.")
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

    try:
        security = SecurityRepository(database_path())
    except SecurityStoreError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2

    if arguments.command == "setup":
        return _setup_command(security)

    try:
        no_accounts = security.user_count() == 0
    except SecurityStoreError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    if no_accounts:
        print(
            "No local accounts exist. Run 'csv-analyzer setup' to create "
            "the initial Maintainer account.",
            file=sys.stderr,
        )
        return 2

    try:
        username = input("Username: ")
        password = getpass.getpass("Password: ")
        session = authenticate(security, username, password)
    except AuthenticationError as error:
        print(f"Sign-in failed: {error}", file=sys.stderr)
        return 3
    except SecurityStoreError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2

    try:
        try:
            if arguments.command == "user":
                return _add_user_command(arguments, session, security)
            if arguments.command == "history":
                return _history_command(arguments, session, security)
            if arguments.command == "report":
                report = generate_report(
                    arguments.csv_path,
                    arguments.output_dir,
                    session,
                    security,
                    required_columns=tuple(arguments.required_column),
                    unique_columns=tuple(arguments.unique_column),
                    workflow_report_path=arguments.workflow_report,
                )
                print("Detailed report generated.")
                print(f"Execution ID: {report['execution']['execution_id']}")
                print(f"HTML report: {arguments.output_dir.resolve() / 'report.html'}")
                return 0
            if arguments.command == "run":
                report = run_workflow(
                    arguments.workflow_path,
                    arguments.report,
                    session,
                    security,
                    detailed_report_directory=arguments.detailed_report_dir,
                )
                print(f"Workflow '{report.workflow_name}' {report.status}.")
                print(f"Execution report: {report.report_path}")
                if report.detailed_report_path is not None:
                    print(
                        f"Detailed report: "
                        f"{Path(report.detailed_report_path) / 'report.html'}"
                    )
                return 0 if report.status == "success" else 1
            if arguments.command == "profile":
                profile = profile_csv(arguments.csv_path, session, security)
                if arguments.json:
                    _print_json(profile.to_dict())
                else:
                    _print_profile(profile)
                return 0
            if arguments.command == "analyze":
                analysis = analyze_csv(arguments.csv_path, session, security)
                if arguments.json:
                    _print_json(analysis.to_dict())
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
                    session,
                    security,
                )
                if arguments.json:
                    _print_json(summary.to_dict())
                else:
                    _print_cleaning_summary(summary)
                return 0

            report = validate_csv(
                arguments.csv_path,
                session,
                security,
                required_columns=tuple(arguments.required_column),
                unique_columns=tuple(arguments.unique_column),
            )
            if arguments.json:
                _print_json(report.to_dict())
            else:
                _print_validation_report(report)
            return 0 if report.is_valid else 1
        except AuthorizationError as error:
            print(f"Access denied: {error}", file=sys.stderr)
            return 3
        except AuthenticationError as error:
            print(f"Sign-in failed: {error}", file=sys.stderr)
            return 3
        except AccountManagementError as error:
            print(f"Account error: {error}", file=sys.stderr)
            return 2
        except (
            CsvInputError,
            CsvCleaningError,
            CsvOutputError,
            WorkflowDefinitionError,
            WorkflowReportError,
            SecurityStoreError,
            JsonOutputError,
            DatasetReportError,
        ) as error:
            print(f"Error: {error}", file=sys.stderr)
            return 2
    finally:
        end_session(security, session)


def _setup_command(security: SecurityRepository) -> int:
    username = input("Create Maintainer username: ")
    password = getpass.getpass("Create password (at least 12 characters): ")
    confirmation = getpass.getpass("Confirm password: ")
    if password != confirmation:
        security.record_audit_event(
            None,
            None,
            "account.initial_setup",
            "failed",
            {"reason": "password confirmation did not match"},
        )
        print("Account setup failed: passwords do not match.", file=sys.stderr)
        return 2
    try:
        setup_initial_maintainer(security, username, password)
    except (AccountManagementError, SecurityStoreError) as error:
        print(f"Account setup failed: {error}", file=sys.stderr)
        return 2
    print(f"Initial Maintainer account '{username.strip()}' created.")
    return 0


def _add_user_command(
    arguments: argparse.Namespace,
    session: UserSession,
    security: SecurityRepository,
) -> int:
    principal = require_permission(security, session, ProtectedAction.ADD_USER)
    password = getpass.getpass("New account password (at least 12 characters): ")
    confirmation = getpass.getpass("Confirm password: ")
    if password != confirmation:
        security.record_audit_event(
            principal.username,
            principal.role,
            ProtectedAction.ADD_USER.value,
            "failed",
            {"reason": "password confirmation did not match"},
        )
        print("Account creation failed: passwords do not match.", file=sys.stderr)
        return 2
    role = UserRole(arguments.role)
    create_user(security, session, arguments.username, role, password)
    print(f"Created account '{arguments.username}' with role '{role.value}'.")
    return 0


def _history_command(
    arguments: argparse.Namespace,
    session: UserSession,
    security: SecurityRepository,
) -> int:
    events = list_history(security, session, arguments.all, arguments.limit)
    result = [
        {
            "event_id": event.event_id,
            "occurred_at": event.occurred_at,
            "username": event.username,
            "role": event.role,
            "action": event.action,
            "outcome": event.outcome,
            "details": event.details,
        }
        for event in events
    ]
    if arguments.json:
        _print_json(result)
    else:
        if not result:
            print("No audit events found.")
        for event in result:
            print(
                f"{event['occurred_at']} {event['username'] or 'unknown'} "
                f"[{event['role'] or 'unknown'}] {event['action']}: {event['outcome']}"
            )
    return 0


def _print_json(value: object) -> None:
    try:
        rendered = json.dumps(value, indent=2, allow_nan=False)
    except (TypeError, ValueError) as error:
        raise JsonOutputError(f"Could not encode command result as JSON: {error}") from error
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
