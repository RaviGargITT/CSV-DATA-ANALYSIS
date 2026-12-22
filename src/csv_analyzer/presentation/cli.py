import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from csv_analyzer.application.profile_csv import profile_csv
from csv_analyzer.domain.profile import CsvProfile
from csv_analyzer.infrastructure.csv_reader import CsvInputError


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="csv-analyzer",
        description="Inspect and profile a CSV file.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    profile_command = commands.add_parser("profile", help="Profile a CSV file.")
    profile_command.add_argument("csv_path", type=Path, help="Path to the CSV file.")
    profile_command.add_argument(
        "--json",
        action="store_true",
        help="Write the profile as JSON.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    arguments = parser.parse_args(argv)
    try:
        profile = profile_csv(arguments.csv_path)
    except CsvInputError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2

    if arguments.json:
        print(json.dumps(profile.to_dict(), indent=2))
    else:
        _print_profile(profile)
    return 0


def _print_profile(profile: CsvProfile) -> None:
    print(f"Rows: {profile.row_count}")
    print(f"Columns: {profile.column_count}")
    print(f"Duplicate rows: {profile.duplicate_row_count}")
    for column in profile.columns:
        print(
            f"\n{column.name}: {column.inferred_type} "
            f"(missing: {column.missing_count}, distinct: {column.distinct_count})"
        )
        if column.minimum is not None:
            print(
                f"  min: {column.minimum}, max: {column.maximum}, "
                f"mean: {column.mean:.6g}"
            )
