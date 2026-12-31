import re


_IDENTIFIER_NAME_PARTS = {
    "guid",
    "id",
    "identifier",
    "index",
    "key",
    "uuid",
}


def identify_column_role(
    name: str,
    values: tuple[str, ...],
) -> tuple[str, str] | None:
    present = tuple(value.strip() for value in values if value.strip())
    distinct_count = len(set(present))
    if not present:
        return None
    if distinct_count == 1:
        return "constant", "One nonblank value; excluded from distributions and correlations."
    if _has_identifier_name(name):
        return "identifier", "Column name indicates an identifier; excluded from measurement analysis."
    if _is_sequential_unique_integer(present, distinct_count):
        return (
            "identifier",
            "Unique sequential integers resemble row identifiers; excluded from measurement analysis.",
        )
    return None


def _has_identifier_name(name: str) -> bool:
    parts = tuple(part for part in re.split(r"[^a-z0-9]+", name.casefold()) if part)
    if any(part in _IDENTIFIER_NAME_PARTS for part in parts):
        return True
    return bool(
        re.search(r"[a-z](?:ID|Id)$", name)
    )


def _is_sequential_unique_integer(
    values: tuple[str, ...],
    distinct_count: int,
) -> bool:
    if len(values) < 10 or distinct_count / len(values) < 0.95:
        return False
    try:
        numbers = tuple(int(value) for value in values)
    except ValueError:
        return False
    minimum = min(numbers)
    maximum = max(numbers)
    return (
        maximum - minimum + 1 == len(numbers)
        and len(set(numbers)) == len(numbers)
    )
