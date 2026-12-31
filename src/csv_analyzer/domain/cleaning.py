from dataclasses import asdict, dataclass


class CsvCleaningError(Exception):
    """Raised when requested cleaning operations cannot be applied."""


@dataclass(frozen=True)
class CleaningOptions:
    trim_whitespace: bool = False
    drop_empty_rows: bool = False
    drop_duplicate_rows: bool = False
    selected_columns: tuple[str, ...] = ()


@dataclass(frozen=True)
class CleanedTable:
    headers: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]
    removed_empty_rows: int
    removed_duplicate_rows: int


@dataclass(frozen=True)
class CleaningSummary:
    output_path: str
    input_row_count: int
    output_row_count: int
    input_column_count: int
    output_column_count: int
    removed_empty_rows: int
    removed_duplicate_rows: int

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def clean_table(
    headers: tuple[str, ...],
    rows: tuple[tuple[str, ...], ...],
    options: CleaningOptions,
) -> CleanedTable:
    selected_indexes = _selected_column_indexes(headers, options.selected_columns)
    output_headers = _select_values(headers, selected_indexes)
    output_rows = tuple(
        _select_values(
            tuple(value.strip() for value in row)
            if options.trim_whitespace
            else row,
            selected_indexes,
        )
        for row in rows
    )

    removed_empty_rows = 0
    if options.drop_empty_rows:
        retained_rows = tuple(row for row in output_rows if any(value.strip() for value in row))
        removed_empty_rows = len(output_rows) - len(retained_rows)
        output_rows = retained_rows

    removed_duplicate_rows = 0
    if options.drop_duplicate_rows:
        output_rows, removed_duplicate_rows = _remove_duplicate_rows(output_rows)

    return CleanedTable(
        headers=output_headers,
        rows=output_rows,
        removed_empty_rows=removed_empty_rows,
        removed_duplicate_rows=removed_duplicate_rows,
    )


def _selected_column_indexes(
    headers: tuple[str, ...],
    selected_columns: tuple[str, ...],
) -> tuple[int, ...]:
    if not selected_columns:
        return tuple(range(len(headers)))
    if len(set(selected_columns)) != len(selected_columns):
        raise CsvCleaningError("A column cannot be selected more than once.")

    header_indexes = {header: index for index, header in enumerate(headers)}
    unknown_columns = tuple(column for column in selected_columns if column not in header_indexes)
    if unknown_columns:
        names = ", ".join(repr(column) for column in unknown_columns)
        raise CsvCleaningError(f"Selected column(s) not found: {names}.")
    return tuple(header_indexes[column] for column in selected_columns)


def _select_values(
    values: tuple[str, ...],
    selected_indexes: tuple[int, ...],
) -> tuple[str, ...]:
    return tuple(values[index] for index in selected_indexes)


def _remove_duplicate_rows(
    rows: tuple[tuple[str, ...], ...],
) -> tuple[tuple[tuple[str, ...], ...], int]:
    seen: set[tuple[str, ...]] = set()
    unique_rows: list[tuple[str, ...]] = []
    for row in rows:
        if row not in seen:
            seen.add(row)
            unique_rows.append(row)
    return tuple(unique_rows), len(rows) - len(unique_rows)
