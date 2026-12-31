from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class ValidationIssue:
    code: str
    message: str
    column: str | None = None
    count: int = 1


@dataclass(frozen=True)
class ValidationFinding:
    rule_code: str
    row_number: int | None
    column: str | None
    value: str | None
    reason: str


@dataclass(frozen=True)
class ValidationReport:
    issues: tuple[ValidationIssue, ...]
    findings: tuple[ValidationFinding, ...] = ()
    headers: tuple[str, ...] = ()
    row_count: int | None = None

    @property
    def is_valid(self) -> bool:
        return not self.issues

    def to_dict(self, include_findings: bool = False) -> dict[str, object]:
        result: dict[str, object] = {
            "is_valid": self.is_valid,
            "issues": [asdict(issue) for issue in self.issues],
        }
        if include_findings:
            result["findings"] = [asdict(finding) for finding in self.findings]
            result["headers"] = list(self.headers)
            result["row_count"] = self.row_count
        return result


def validate_table(
    headers: tuple[str, ...],
    rows: tuple[tuple[str, ...], ...],
    required_columns: tuple[str, ...] = (),
    unique_columns: tuple[str, ...] = (),
) -> ValidationReport:
    required_issues, required_findings = _check_required_columns(
        headers,
        required_columns,
    )
    missing_issues, missing_findings = _check_missing_values(headers, rows)
    duplicate_issues, duplicate_findings = _check_duplicate_rows(rows)
    unique_issues, unique_findings = _check_unique_columns(
        headers,
        rows,
        unique_columns,
    )
    return ValidationReport(
        issues=(
            *required_issues,
            *missing_issues,
            *duplicate_issues,
            *unique_issues,
        ),
        findings=(
            *required_findings,
            *missing_findings,
            *duplicate_findings,
            *unique_findings,
        ),
        headers=headers,
        row_count=len(rows),
    )


def _check_required_columns(
    headers: tuple[str, ...],
    required_columns: tuple[str, ...],
) -> tuple[list[ValidationIssue], list[ValidationFinding]]:
    available_columns = set(headers)
    missing_columns = tuple(
        column for column in required_columns if column not in available_columns
    )
    issues = [
        ValidationIssue(
            code="missing_required_column",
            message=f"Required column '{column}' is missing from the CSV header.",
            column=column,
        )
        for column in missing_columns
    ]
    findings = [
        ValidationFinding(
            rule_code="missing_required_column",
            row_number=None,
            column=column,
            value=None,
            reason="Required column is absent from the CSV header.",
        )
        for column in missing_columns
    ]
    return issues, findings


def _check_missing_values(
    headers: tuple[str, ...],
    rows: tuple[tuple[str, ...], ...],
) -> tuple[list[ValidationIssue], list[ValidationFinding]]:
    issues: list[ValidationIssue] = []
    findings: list[ValidationFinding] = []
    for index, column in enumerate(headers):
        missing_rows = tuple(
            (row_number, row[index])
            for row_number, row in enumerate(rows, start=1)
            if not row[index].strip()
        )
        missing_count = len(missing_rows)
        if missing_count:
            issues.append(
                ValidationIssue(
                    code="missing_values",
                    message=f"Column '{column}' contains {missing_count} missing value(s).",
                    column=column,
                    count=missing_count,
                )
            )
            findings.extend(
                ValidationFinding(
                    rule_code="missing_values",
                    row_number=row_number,
                    column=column,
                    value=value,
                    reason="Value is blank or contains whitespace only.",
                )
                for row_number, value in missing_rows
            )
    return issues, findings


def _check_duplicate_rows(
    rows: tuple[tuple[str, ...], ...],
) -> tuple[list[ValidationIssue], list[ValidationFinding]]:
    seen: set[tuple[str, ...]] = set()
    duplicate_count = 0
    findings: list[ValidationFinding] = []
    for row_number, row in enumerate(rows, start=1):
        if row in seen:
            duplicate_count += 1
            findings.append(
                ValidationFinding(
                    rule_code="duplicate_rows",
                    row_number=row_number,
                    column=None,
                    value=repr(row),
                    reason="This row repeats an earlier complete row.",
                )
            )
        else:
            seen.add(row)

    if not duplicate_count:
        return [], findings
    return (
        [
            ValidationIssue(
                code="duplicate_rows",
                message=f"CSV contains {duplicate_count} duplicate row(s).",
                count=duplicate_count,
            )
        ],
        findings,
    )


def _check_unique_columns(
    headers: tuple[str, ...],
    rows: tuple[tuple[str, ...], ...],
    unique_columns: tuple[str, ...],
) -> tuple[list[ValidationIssue], list[ValidationFinding]]:
    column_indexes = {name: index for index, name in enumerate(headers)}
    issues: list[ValidationIssue] = []
    findings: list[ValidationFinding] = []
    for column in unique_columns:
        if column not in column_indexes:
            issues.append(
                ValidationIssue(
                    code="unknown_unique_column",
                    message=f"Unique column '{column}' is not present in the CSV header.",
                    column=column,
                )
            )
            findings.append(
                ValidationFinding(
                    rule_code="unknown_unique_column",
                    row_number=None,
                    column=column,
                    value=None,
                    reason="Configured unique column is absent from the CSV header.",
                )
            )
            continue

        seen: dict[str, int] = {}
        duplicate_count = 0
        column_index = column_indexes[column]
        for row_number, row in enumerate(rows, start=1):
            value = row[column_index]
            if not value.strip():
                continue
            if value in seen:
                duplicate_count += 1
                findings.append(
                    ValidationFinding(
                        rule_code="duplicate_values",
                        row_number=row_number,
                        column=column,
                        value=value,
                        reason=(
                            f"Value duplicates the value first seen in data row "
                            f"{seen[value]}."
                        ),
                    )
                )
            else:
                seen[value] = row_number

        if duplicate_count:
            issues.append(
                ValidationIssue(
                    code="duplicate_values",
                    message=(
                        f"Column '{column}' contains {duplicate_count} "
                        "duplicate non-empty value(s)."
                    ),
                    column=column,
                    count=duplicate_count,
                )
            )
    return issues, findings
