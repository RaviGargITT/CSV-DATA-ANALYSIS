import argparse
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
from csv_analyzer.domain.cleaning import CleaningOptions, CsvCleaningError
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
from csv_analyzer.presentation.cli_output import (
    JsonOutputError,
    _print_analysis,
    _print_cleaning_summary,
    _print_json,
    _print_profile,
    _print_validation_report,
)
from csv_analyzer.presentation.cli_parser import _build_parser
from csv_analyzer.presentation import password_input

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
        password = password_input.read_password("Password: ")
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
                print(f"PDF report: {arguments.output_dir.resolve() / 'report.pdf'}")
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
                        f"{Path(report.detailed_report_path) / 'report.pdf'}"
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
            ValueError,
            TypeError,
            OverflowError,
        ) as error:
            print(f"Error: {error}", file=sys.stderr)
            return 2
    finally:
        end_session(security, session)

def _setup_command(security: SecurityRepository) -> int:
    username = input("Create Maintainer username: ")
    password = password_input.read_password(
        "Create password (at least 12 characters): "
    )
    confirmation = password_input.read_password("Confirm password: ")
    if password != confirmation:
        try:
            security.record_audit_event(
                None,
                None,
                "account.initial_setup",
                "failed",
                {"reason": "password confirmation did not match"},
            )
        except SecurityStoreError as error:
            print(f"Account setup failed: {error}", file=sys.stderr)
            return 2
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
    password = password_input.read_password(
        "New account password (at least 12 characters): "
    )
    confirmation = password_input.read_password("Confirm password: ")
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

