from collections import Counter
from dataclasses import asdict, dataclass
from math import fsum
from statistics import mean

from csv_analyzer.domain.profile import ColumnProfile, CsvProfile, profile_rows


@dataclass(frozen=True)
class ValueFrequency:
    value: str
    count: int


@dataclass(frozen=True)
class ColumnAnalysis:
    name: str
    inferred_type: str
    present_count: int
    missing_count: int
    distinct_count: int
    minimum: float | int | None = None
    maximum: float | int | None = None
    total: float | int | None = None
    total_note: str | None = None
    mean: float | None = None
    top_values: tuple[ValueFrequency, ...] = ()


@dataclass(frozen=True)
class QualityAssessment:
    score: float | None
    completeness_score: float | None
    row_uniqueness_score: float | None
    formula: str
    explanation: str


@dataclass(frozen=True)
class AnalysisReport:
    row_count: int
    column_count: int
    duplicate_row_count: int
    columns: tuple[ColumnAnalysis, ...]
    quality: QualityAssessment

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def analyze_table(
    headers: tuple[str, ...],
    rows: tuple[tuple[str, ...], ...],
) -> AnalysisReport:
    profile = profile_rows(headers, rows)
    column_analyses = tuple(
        _analyze_column(index, column, rows)
        for index, column in enumerate(profile.columns)
    )
    return AnalysisReport(
        row_count=profile.row_count,
        column_count=profile.column_count,
        duplicate_row_count=profile.duplicate_row_count,
        columns=column_analyses,
        quality=_assess_quality(profile),
    )


def _analyze_column(
    index: int,
    profile: ColumnProfile,
    rows: tuple[tuple[str, ...], ...],
) -> ColumnAnalysis:
    values = tuple(row[index] for row in rows)
    present_values = tuple(value for value in values if value.strip())
    numeric_types = {"integer", "number"}

    if profile.inferred_type in numeric_types:
        numeric_values = tuple(
            int(value) if profile.inferred_type == "integer" else float(value)
            for value in present_values
        )
        total_note = None
        if profile.inferred_type == "integer":
            total = sum(numeric_values)
        else:
            try:
                total = fsum(numeric_values)
            except OverflowError:
                total = None
                total_note = (
                    "The total exceeds the finite floating-point range."
                )
        return ColumnAnalysis(
            name=profile.name,
            inferred_type=profile.inferred_type,
            present_count=len(present_values),
            missing_count=profile.missing_count,
            distinct_count=profile.distinct_count,
            minimum=min(numeric_values) if numeric_values else None,
            maximum=max(numeric_values) if numeric_values else None,
            total=total if numeric_values else None,
            total_note=total_note,
            mean=mean(numeric_values) if numeric_values else None,
        )

    top_values = ()
    if profile.inferred_type in {"text", "boolean"}:
        frequencies = Counter(present_values)
        top_values = tuple(
            ValueFrequency(value=value, count=count)
            for value, count in sorted(
                frequencies.items(),
                key=lambda item: (-item[1], item[0]),
            )[:5]
        )

    return ColumnAnalysis(
        name=profile.name,
        inferred_type=profile.inferred_type,
        present_count=len(present_values),
        missing_count=profile.missing_count,
        distinct_count=profile.distinct_count,
        top_values=top_values,
    )


def _assess_quality(profile: CsvProfile) -> QualityAssessment:
    formula = (
        "Overall = (completeness + row uniqueness) / 2. "
        "Completeness = non-missing cells / all data cells * 100. "
        "Row uniqueness = (rows - duplicate rows) / rows * 100; "
        "each repeated row after its first occurrence counts as a duplicate."
    )
    if profile.row_count == 0:
        return QualityAssessment(
            score=None,
            completeness_score=None,
            row_uniqueness_score=None,
            formula=formula,
            explanation="No data rows; quality scores are not applicable.",
        )

    cell_count = profile.row_count * profile.column_count
    missing_count = sum(column.missing_count for column in profile.columns)
    completeness_score = (
        100.0 if cell_count == 0 else 100 * (cell_count - missing_count) / cell_count
    )
    row_uniqueness_score = (
        100 * (profile.row_count - profile.duplicate_row_count) / profile.row_count
    )
    score = (completeness_score + row_uniqueness_score) / 2
    explanation = (
        f"Completeness is {completeness_score:.2f}% "
        f"({missing_count} missing of {cell_count} data cells); "
        f"row uniqueness is {row_uniqueness_score:.2f}% "
        f"({profile.duplicate_row_count} duplicate rows of {profile.row_count})."
    )
    return QualityAssessment(
        score=score,
        completeness_score=completeness_score,
        row_uniqueness_score=row_uniqueness_score,
        formula=formula,
        explanation=explanation,
    )
