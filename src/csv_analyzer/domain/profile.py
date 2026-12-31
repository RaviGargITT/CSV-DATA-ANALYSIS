import math
from dataclasses import asdict, dataclass
from statistics import mean
from typing import Iterable


@dataclass(frozen=True)
class ColumnProfile:
    name: str
    inferred_type: str
    missing_count: int
    distinct_count: int
    minimum: float | int | None = None
    maximum: float | int | None = None
    mean: float | None = None


@dataclass(frozen=True)
class CsvProfile:
    row_count: int
    column_count: int
    duplicate_row_count: int
    columns: tuple[ColumnProfile, ...]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def profile_rows(
    headers: tuple[str, ...],
    rows: Iterable[tuple[str, ...]],
) -> CsvProfile:
    row_list = tuple(rows)
    column_profiles = tuple(
        _profile_column(name, (row[index] for row in row_list))
        for index, name in enumerate(headers)
    )
    return CsvProfile(
        row_count=len(row_list),
        column_count=len(headers),
        duplicate_row_count=_count_duplicate_rows(row_list),
        columns=column_profiles,
    )


def _profile_column(name: str, values: Iterable[str]) -> ColumnProfile:
    value_list = tuple(values)
    present_values = tuple(value for value in value_list if value.strip())
    inferred_type, numeric_values = _infer_type(present_values)

    if numeric_values:
        return ColumnProfile(
            name=name,
            inferred_type=inferred_type,
            missing_count=len(value_list) - len(present_values),
            distinct_count=len(set(present_values)),
            minimum=min(numeric_values),
            maximum=max(numeric_values),
            mean=mean(numeric_values),
        )

    return ColumnProfile(
        name=name,
        inferred_type=inferred_type,
        missing_count=len(value_list) - len(present_values),
        distinct_count=len(set(present_values)),
    )


def _infer_type(values: tuple[str, ...]) -> tuple[str, tuple[float | int, ...]]:
    if not values:
        return "empty", ()

    if all(value.casefold() in {"true", "false"} for value in values):
        return "boolean", ()

    try:
        integer_values = tuple(int(value) for value in values)
    except ValueError:
        integer_values = ()
    else:
        try:
            if all(math.isfinite(float(integer_value)) for integer_value in integer_values):
                return "integer", integer_values
        except (OverflowError, ValueError):
            return "text", ()
        return "text", ()

    try:
        numeric_values = tuple(float(value) for value in values)
    except ValueError:
        return "text", ()
    if not all(math.isfinite(value) for value in numeric_values):
        return "text", ()

    return "number", numeric_values


def _count_duplicate_rows(rows: tuple[tuple[str, ...], ...]) -> int:
    seen: set[tuple[str, ...]] = set()
    duplicate_count = 0
    for row in rows:
        if row in seen:
            duplicate_count += 1
        else:
            seen.add(row)
    return duplicate_count
