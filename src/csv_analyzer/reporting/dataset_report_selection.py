DETAILED_COLUMN_LIMIT = 25
_COMPLETENESS_WEIGHT = 0.55
_TYPE_USEFULNESS_WEIGHT = 0.3
_DIVERSITY_WEIGHT = 0.15
_DIVERSITY_CAP = 20
_HIGH_CARDINALITY_MIN_VALUES = 20
_HIGH_CARDINALITY_RATIO = 0.9
_HIGH_CARDINALITY_PENALTY = 0.4

_TYPE_USEFULNESS = {
    "integer": 1.0,
    "number": 1.0,
    "date": 0.9,
    "categorical": 0.8,
    "boolean": 0.8,
    "mixed": 0.45,
    "text": 0.4,
}


def select_detailed_columns(
    columns: tuple[dict[str, object], ...],
    row_count: int,
) -> tuple[dict[str, object], ...]:
    if row_count == 0:
        return ()

    candidates = [
        (index, column)
        for index, column in enumerate(columns)
        if column.get("analysis_role") not in {"identifier", "constant"}
    ]
    ranked = sorted(
        candidates,
        key=lambda item: (-_usefulness_score(item[1], row_count), item[0]),
    )
    selected_indexes = {
        index for index, _column in ranked[:DETAILED_COLUMN_LIMIT]
    }
    return tuple(
        column
        for index, column in enumerate(columns)
        if index in selected_indexes
    )


def _usefulness_score(column: dict[str, object], row_count: int) -> float:
    present_count = int(column["present_count"])
    unique_count = int(column["unique_count"])
    completeness = present_count / row_count
    diversity = min(unique_count / _DIVERSITY_CAP, 1.0)
    type_usefulness = _TYPE_USEFULNESS.get(str(column["inferred_type"]), 0.3)

    if (
        str(column["inferred_type"]) in {"categorical", "text", "boolean"}
        and present_count >= _HIGH_CARDINALITY_MIN_VALUES
        and unique_count / present_count >= _HIGH_CARDINALITY_RATIO
    ):
        diversity = 0.0
        type_usefulness *= _HIGH_CARDINALITY_PENALTY

    return (
        completeness * _COMPLETENESS_WEIGHT
        + type_usefulness * _TYPE_USEFULNESS_WEIGHT
        + diversity * _DIVERSITY_WEIGHT
    )


def selection_note(selected_count: int, total_count: int) -> str:
    return (
        f"Showing {selected_count} of {total_count} columns. Selection "
        "excludes identifier and constant fields, then prioritizes data "
        "completeness (55%), recognized types (30%), and useful value "
        "diversity (15%). Near-unique text/category fields are ranked lower. "
        "Full column statistics and correlations remain available in "
        "report.json and the CSV exports."
    )
