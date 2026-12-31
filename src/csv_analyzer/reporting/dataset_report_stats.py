import math
import statistics
from collections import Counter
from datetime import date, datetime

from csv_analyzer.domain.profile import ColumnProfile
from csv_analyzer.reporting.dataset_report_roles import identify_column_role


def _analyze_column(
    index: int,
    profile: ColumnProfile,
    rows: tuple[tuple[str, ...], ...],
) -> dict[str, object]:
    values = tuple(row[index] for row in rows)
    role = identify_column_role(profile.name, values)
    present = tuple(value.strip() for value in values if value.strip())
    frequencies = Counter(present)
    result: dict[str, object] = {
        "name": profile.name,
        "inferred_type": profile.inferred_type,
        "present_count": len(present),
        "present_percentage": _percentage(len(present), len(values)),
        "missing_count": profile.missing_count,
        "missing_percentage": _percentage(profile.missing_count, len(values)),
        "unique_count": len(frequencies),
        "duplicate_value_count": len(present) - len(frequencies),
        "duplicate_value_percentage": _percentage(
            len(present) - len(frequencies),
            len(present),
        ),
        "statistics_status": "not_applicable",
        "statistics_note": "Column is not inferred as a homogeneous numeric/date column.",
        "analysis_role": "measurement",
        "mode": _modes(frequencies),
        "frequencies": [
            {"value": value, "count": count, "percentage": _percentage(count, len(present))}
            for value, count in sorted(
                frequencies.items(),
                key=lambda item: (-item[1], item[0]),
            )
        ],
        "outliers": [],
    }
    if role is not None:
        result["analysis_role"], result["analysis_note"] = role
        result["statistics_status"] = "excluded"
        result["statistics_note"] = role[1]
        result["mode"] = []
        result["frequencies"] = []
        if role[0] == "identifier":
            result["unique_count"] = len(set(present))
            result["duplicate_value_count"] = len(present) - len(set(present))
        return result
    if not present:
        result["statistics_note"] = "No non-missing values are available."
        result["statistics_status"] = "unavailable"
        return result

    date_values = _parse_dates(present)
    if date_values is not None:
        date_set = set(date_values)
        result.update(
            {
                "inferred_type": "date",
                "statistics_status": "available",
                "statistics_note": "ISO-formatted dates; numeric statistics do not apply.",
                "minimum": min(date_values).isoformat(),
                "maximum": max(date_values).isoformat(),
                "date_span_days": (max(date_values) - min(date_values)).days,
                "unique_count": len(date_set),
                "duplicate_value_count": len(present) - len(date_set),
            }
        )
        return result

    numbers = _parse_numbers(
        present,
        preserve_integer=profile.inferred_type == "integer",
    )
    if numbers is not None:
        quartiles = {
            str(percentile): _percentile(numbers, percentile)
            for percentile in (0, 25, 50, 75, 90, 95, 100)
        }
        q1 = _percentile(numbers, 25)
        median = _percentile(numbers, 50)
        q3 = _percentile(numbers, 75)
        try:
            deviation = statistics.pstdev(numbers) if len(numbers) > 1 else None
        except (OverflowError, ValueError):
            deviation = None
        if deviation is not None and not math.isfinite(deviation):
            deviation = None
        try:
            average = statistics.mean(numbers)
        except (OverflowError, ValueError):
            average = None
        if average is not None and not math.isfinite(average):
            average = None
        result.update(
            {
                "inferred_type": profile.inferred_type,
                "statistics_status": "available",
                "statistics_note": (
                    "Standard deviation is population standard deviation (ddof=0). "
                    "Percentiles use linear interpolation. Standard deviation "
                    "is undefined for fewer than two present values."
                ),
                "minimum": min(numbers),
                "maximum": max(numbers),
                "mean": average,
                "median": median,
                "standard_deviation": deviation,
                "percentiles": quartiles,
                "mode": _modes(Counter(numbers)),
                "histogram": _histogram(numbers),
            }
        )
        iqr = q3 - q1
        lower_candidate = q1 - 1.5 * iqr
        upper_candidate = q3 + 1.5 * iqr
        lower_bound = lower_candidate if math.isfinite(lower_candidate) else None
        upper_bound = upper_candidate if math.isfinite(upper_candidate) else None
        outliers = []
        for row_number, raw_value in enumerate(values, start=1):
            if not raw_value.strip():
                continue
            numeric_value = (
                int(raw_value.strip())
                if profile.inferred_type == "integer"
                else float(raw_value.strip())
            )
            if (
                lower_bound is not None and numeric_value < lower_bound
            ) or (
                upper_bound is not None and numeric_value > upper_bound
            ):
                outliers.append(
                    {
                        "row_number": row_number,
                        "value": raw_value,
                        "lower_bound": lower_bound,
                        "upper_bound": upper_bound,
                        "method": "1.5*IQR",
                    }
                )
        result["outliers"] = outliers
        return result

    numeric_count = sum(_is_number(value) for value in present)
    date_count = sum(_parse_date(value) is not None for value in present)
    if numeric_count or date_count:
        result.update(
            {
                "inferred_type": "mixed",
                "statistics_status": "partial",
                "statistics_note": (
                    "Mixed values detected; numeric/date aggregate statistics "
                    "are intentionally not calculated."
                ),
                "numeric_value_count": numeric_count,
                "non_numeric_value_count": len(present) - numeric_count,
            }
        )
    else:
        result.update(
            {
                "inferred_type": "categorical",
                "statistics_status": "available",
                "statistics_note": "Categorical frequency statistics.",
            }
        )
    return result



def _parse_numbers(
    values: tuple[str, ...],
    preserve_integer: bool = False,
) -> tuple[float, ...] | tuple[int, ...] | None:
    parsed: list[float] | list[int] = []
    try:
        for value in values:
            if preserve_integer:
                number = int(value)
                if not math.isfinite(float(number)):
                    return None
            else:
                number = float(value)
                if not math.isfinite(number):
                    return None
            parsed.append(number)
    except ValueError:
        return None
    return tuple(parsed)



def _is_number(value: str) -> bool:
    try:
        return math.isfinite(float(value))
    except ValueError:
        return False



def _parse_date(value: str) -> date | None:
    try:
        return date.fromisoformat(value)
    except ValueError:
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
        except ValueError:
            return None



def _parse_dates(values: tuple[str, ...]) -> tuple[date, ...] | None:
    parsed = tuple(_parse_date(value) for value in values)
    if not all(item is not None for item in parsed):
        return None
    return tuple(item for item in parsed if item is not None)



def _percentile(values: tuple[float, ...], percentile: int) -> float:
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * percentile / 100
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    fraction = position - lower
    return _interpolate(ordered[lower], ordered[upper], fraction)



def _histogram(values: tuple[float, ...], bin_count: int = 10) -> list[dict[str, object]]:
    minimum = min(values)
    maximum = max(values)
    if minimum == maximum:
        return [{"lower": minimum, "upper": maximum, "count": len(values)}]
    scale = max(abs(minimum), abs(maximum))
    scaled_minimum = minimum / scale
    scaled_maximum = maximum / scale
    scaled_span = scaled_maximum - scaled_minimum
    if scaled_span == 0:
        return [{"lower": minimum, "upper": maximum, "count": len(values)}]
    counts = [0] * bin_count
    for value in values:
        position = (value / scale - scaled_minimum) / scaled_span
        bin_index = min(int(position * bin_count), bin_count - 1)
        counts[bin_index] += 1
    return [
        {
            "lower": _interpolate(minimum, maximum, index / bin_count),
            "upper": _interpolate(minimum, maximum, (index + 1) / bin_count),
            "count": count,
        }
        for index, count in enumerate(counts)
    ]



def _interpolate(start: float, end: float, fraction: float) -> float:
    return start * (1 - fraction) + end * fraction



def _modes(frequencies: Counter) -> list[dict[str, object]]:
    if not frequencies:
        return []
    maximum = max(frequencies.values())
    return [
        {"value": value, "count": maximum}
        for value in sorted(value for value, count in frequencies.items() if count == maximum)
    ]



def _percentage(numerator: int, denominator: int) -> float | None:
    if denominator == 0:
        return None
    return numerator * 100 / denominator

