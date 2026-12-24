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

Steps 1 through 5 are in place. The `profile` command reads a CSV as UTF-8 (also
accepting a UTF-8 BOM), checks its header and row widths, and displays:

- Row and column counts.
- Per-column inferred type, missing value count, and distinct value count.
- Minimum, maximum, and mean for integer and numeric columns.
- Number of duplicate rows.

Type inference is intentionally conservative: it recognizes booleans,
integers, and numbers; other non-empty values are reported as text. It does
not modify the source file.

The `validate` command checks for blank values in any column and duplicate
rows. Optional `--required-column` checks that columns exist in the header;
`--unique-column` checks that non-empty values are unique. It reports all
findings without changing the CSV. Exit code `0` means no issues, `1` means
validation findings, and `2` means the file could not be read or parsed.

The `clean` command applies only explicitly requested operations: trimming cell
whitespace, removing fully blank rows, removing duplicate rows, and selecting
columns. Operations run in that order; duplicate rows are compared after
trimming and column selection. The first matching row is retained. The source
is never modified, the output path is required, and existing output files are
not overwritten. The command prints a row/column and removal summary; `--json`
returns the same summary as JSON. It exits with code `0` when the output is
written and `2` when input, options, or output paths are invalid.

The `analyze` command adds numeric totals and the five most frequent non-numeric
values to the profile, then calculates an explainable quality score. The score
is the equal-weight average of completeness (non-missing data cells divided by
all data cells) and row uniqueness (rows minus repeated rows, divided by rows).
The report includes both component scores and their counts. Files with no data
rows have no quality score. This is a simple, transparent indicator, not a
substitute for domain-specific validation rules.

## Project layout

```text
.
├── README.md
├── pyproject.toml
├── examples/                  # Small CSVs for trying the CLI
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
csv-analyzer analyze .\data\example.csv
csv-analyzer analyze .\data\example.csv --json
csv-analyzer validate .\data\example.csv
csv-analyzer validate .\data\example.csv --required-column id --unique-column id
csv-analyzer validate .\data\example.csv --json
csv-analyzer clean .\data\example.csv --output .\data\cleaned.csv --trim-whitespace --drop-empty-rows --drop-duplicate-rows
csv-analyzer clean .\data\example.csv --output .\data\selected.csv --select-column id --select-column name
```

Use `--json` with `profile`, `analyze`, `validate`, or `clean` to write the
corresponding result to standard output as JSON.

Try the included examples from the project root:

```powershell
csv-analyzer profile .\examples\customers.csv
csv-analyzer analyze .\examples\customers.csv
csv-analyzer validate .\examples\customers.csv --required-column customer_id --unique-column customer_id
csv-analyzer validate .\examples\customers_messy.csv --required-column customer_id --unique-column customer_id
csv-analyzer clean .\examples\customers_messy.csv --output "$env:TEMP\customers_cleaned.csv" --trim-whitespace --drop-empty-rows --drop-duplicate-rows
```

The clean example should validate successfully. The messy example is
intentionally invalid; validation returns exit code `1` and reports missing
values and duplicates. Cleaning it should create a file matching
`customers.csv` in your Windows temporary folder. Tests also exercise these
sample inputs with the CLI.
