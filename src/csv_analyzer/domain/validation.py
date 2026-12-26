from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class ValidationIssue:
    code: str
    message: str
    column: str | None = None
    count: int = 1


@dataclass(frozen=True)
class ValidationReport:
    issues: tuple[ValidationIssue, ...]

    @property
    def is_valid(self) -> bool:
        return not self.issues

    def to_dict(self) -> dict[str, object]:
        return {
            "is_valid": self.is_valid,
            "issues": [asdict(issue) for issue in self.issues],
        }


def validate_table(
    headers: tuple[str, ...],
    rows: tuple[tuple[str, ...], ...],
    required_columns: tuple[str, ...] = (),
    unique_columns: tuple[str, ...] = (),
) -> ValidationReport:
    issues = [
        *_check_required_columns(headers, required_columns),
        *_check_missing_values(headers, rows),
        *_check_duplicate_rows(rows),
        *_check_unique_columns(headers, rows, unique_columns),
    ]
    return ValidationReport(issues=tuple(issues))


def _check_required_columns(
    headers: tuple[str, ...],
    required_columns: tuple[str, ...],
) -> list[ValidationIssue]:
    available_columns = set(headers)
    return [
        ValidationIssue(
            code="missing_required_column",
            message=f"Required column '{column}' is missing from the CSV header.",
            column=column,
        )
        for column in required_columns
        if column not in available_columns
    ]


def _check_missing_values(
    headers: tuple[str, ...],
    rows: tuple[tuple[str, ...], ...],
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    for index, column in enumerate(headers):
        missing_count = sum(not row[index].strip() for row in rows)
        if missing_count:
            issues.append(
                ValidationIssue(
                    code="missing_values",
                    message=f"Column '{column}' contains {missing_count} missing value(s).",
                    column=column,
                    count=missing_count,
                )
            )
    return issues


def _check_duplicate_rows(rows: tuple[tuple[str, ...], ...]) -> list[ValidationIssue]:
    seen: set[tuple[str, ...]] = set()
    duplicate_count = 0
    for row in rows:
        if row in seen:
            duplicate_count += 1
        else:
            seen.add(row)

    if not duplicate_count:
        return []
    return [
        ValidationIssue(
            code="duplicate_rows",
            message=f"CSV contains {duplicate_count} duplicate row(s).",
            count=duplicate_count,
        )
    ]


def _check_unique_columns(
    headers: tuple[str, ...],
    rows: tuple[tuple[str, ...], ...],
    unique_columns: tuple[str, ...],
) -> list[ValidationIssue]:
    column_indexes = {name: index for index, name in enumerate(headers)}
    issues: list[ValidationIssue] = []
    for column in unique_columns:
        if column not in column_indexes:
            issues.append(
                ValidationIssue(
                    code="unknown_unique_column",
                    message=f"Unique column '{column}' is not present in the CSV header.",
                    column=column,
                )
            )
            continue

        seen: set[str] = set()
        duplicate_count = 0
        column_index = column_indexes[column]
        for row in rows:
            value = row[column_index]
            if not value.strip():
                continue
            if value in seen:
                duplicate_count += 1
            else:
                seen.add(value)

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
    return issues
