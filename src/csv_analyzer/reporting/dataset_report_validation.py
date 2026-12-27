from csv_analyzer.domain.validation import ValidationReport
from csv_analyzer.reporting.dataset_report_stats import _percentage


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

