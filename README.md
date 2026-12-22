# CSV Data Analysis & Reporting Platform

A local Python command-line application for inspecting, validating, cleaning,
and analyzing CSV files, then producing traceable reports. Source files are
read-only by default; derived data and reports will be written separately.

## Development roadmap

1. **Define scope and create the project foundation** — establish the MVP,
   package boundaries, development configuration, and test layout.
2. **Load and profile CSV files** — report columns, inferred types, missing
   values, duplicate rows, and basic numeric statistics; handle invalid input
   with clear errors.
3. **Validate data** — add reusable rules and report data issues.
4. **Clean and transform data** — make changes explicit and preserve source
   files.
5. **Analyze data and assess quality** — add summaries and explainable quality
   results.
6. **Create workflows and reports** — make tasks repeatable and represent
   failed runs accurately.
7. **Add local users, permissions, and audit history** — enforce permissions
   in application logic and record protected actions.
8. **Harden and document the application** — test end-to-end behavior and
   describe usage and limitations.

## Implemented

Steps 1 and 2 are in place. The `profile` command reads a CSV as UTF-8 (also
accepting a UTF-8 BOM), checks its header and row widths, and displays:

- Row and column counts.
- Per-column inferred type, missing value count, and distinct value count.
- Minimum, maximum, and mean for integer and numeric columns.
- Number of duplicate rows.

Type inference is intentionally conservative: it recognizes booleans,
integers, and numbers; other non-empty values are reported as text. It does
not modify the source file.

## Project layout

```text
.
├── README.md
├── pyproject.toml
├── src/
│   └── csv_analyzer/
│       ├── application/       # Use-case orchestration
│       ├── domain/            # Core data structures and profiling rules
│       ├── infrastructure/    # CSV file input
│       ├── presentation/      # CLI commands and output
│       └── reporting/         # Reserved for report generation
└── tests/
    ├── integration/
    └── unit/
```

## Clean Code practices

- Use clear names and keep functions focused on one responsibility.
- Separate CLI presentation, application orchestration, domain rules, and file
  input.
- Prefer straightforward solutions and avoid unnecessary duplication or
  abstraction.
- Make invalid input and failures explicit and actionable.
- Test observable behavior, including important edge cases.
- Refactor incrementally while preserving intended behavior.

## Setup and usage

Requires Python 3.11 or newer.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -e ".[dev]"
py -m pytest
```

Profile a file:

```powershell
csv-analyzer profile .\data\example.csv
csv-analyzer profile .\data\example.csv --json
```

The JSON option writes the same profile to standard output as JSON.
