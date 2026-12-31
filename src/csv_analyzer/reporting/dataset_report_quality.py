import math
import statistics
from itertools import combinations

from csv_analyzer.domain.analysis import AnalysisReport
from csv_analyzer.reporting.dataset_report_stats import _percentage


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
        and column.get("analysis_role") not in {"identifier", "constant"}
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
                # A valid paired sample can still be mathematically undefined,
                # such as a constant column or insufficient data.
                status = "undefined"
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

