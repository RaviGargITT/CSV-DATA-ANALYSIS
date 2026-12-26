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

Steps 1 through 8 are in place. The `profile` command reads a CSV as UTF-8 (also
accepting a UTF-8 BOM), checks its header and row widths, and displays:

- Row and column counts.
- Per-column inferred type, missing value count, and distinct value count.
- Minimum, maximum, and mean for integer and numeric columns.
- Number of duplicate rows.

Type inference is intentionally conservative: it recognizes booleans,
integers, and finite numbers; other non-empty values, including NaN/infinity
tokens and integers outside the finite floating-point range, are reported as
text. Profiling does not modify the source file.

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
If a floating-point total exceeds the representable range, the report leaves
the total unavailable and explains why. JSON output rejects non-standard
`NaN`/infinity values.

The `run` command executes a JSON workflow containing ordered `profile`,
`validate`, `clean`, and `analyze` steps. A clean step writes to a separate CSV;
following steps use that cleaned output. A validation failure or processing
error marks the workflow failed, stops later steps, and is recorded in the JSON
execution report. The report includes each attempted step, its result or
failure, timestamps, and overall status. Reports are written even for failed
runs, and existing report files are never overwritten.

Workflow input and output paths are resolved relative to the workflow JSON
file unless absolute paths are supplied. Workflow definitions reject unknown
fields and invalid step options rather than silently ignoring them.

Local accounts are stored in SQLite in the user's `~/.csv-analyzer/` directory
by default; set `CSV_ANALYZER_DB` to use a different database path. Passwords
are stored as salted PBKDF2-HMAC-SHA256 verifiers, never as plain text. The
application asks users to sign in for each CLI invocation and ends the session
when that command finishes. The first account is created with `setup`; only a
Maintainer can create additional accounts.

| Capability | Operator | Maintainer | Reviewer |
| --- | --- | --- | --- |
| Profile, analyze, validate | Yes | Yes | Yes |
| Clean data and run workflows | Yes | Yes | No |
| Add user accounts | No | Yes | No |
| View own audit history | Yes | Yes | Yes |
| View all users' audit history | No | Yes | No |

Permissions are checked in application services, not just in the CLI. Protected
actions and access denials are recorded in a local append-only audit table;
the application provides no way to edit or delete those events. Audit details
avoid CSV cell contents. The SQLite database should still be protected as a
local file by the operating system.

Step 8 adds end-to-end regression tests and documents current behavior and
limitations. Run all tests with `python -m pytest`.

## Project layout

```text
.
├── README.md
├── pyproject.toml
├── examples/                  # Small CSVs for trying the CLI
├── src/
│   └── csv_analyzer/
│       ├── application/       # Use cases, authentication and authorization
│       ├── domain/            # Core data structures and analysis rules
│       ├── infrastructure/    # CSV, workflow, account and audit storage
│       ├── presentation/      # CLI commands and output
│       └── reporting/         # Workflow execution reports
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

Create the initial Maintainer account once, then sign in whenever the CLI
prompts. Passwords are entered through a hidden prompt:

```powershell
csv-analyzer setup
```

Create additional accounts while signed in as a Maintainer:

```powershell
csv-analyzer user add operator1 --role operator
csv-analyzer user add reviewer1 --role reviewer
```

View your audit history, or all history as a Maintainer:

```powershell
csv-analyzer history
csv-analyzer history --all --json
```

Protected commands require an account and prompt for credentials:

```powershell
csv-analyzer profile .\data\example.csv
csv-analyzer profile .\data\example.csv --json
csv-analyzer analyze .\data\example.csv
csv-analyzer analyze .\data\example.csv --json
csv-analyzer run .\examples\customer_workflow.json --report .\reports\customer_run.json
csv-analyzer validate .\data\example.csv
csv-analyzer validate .\data\example.csv --required-column id --unique-column id
csv-analyzer validate .\data\example.csv --json
csv-analyzer clean .\data\example.csv --output .\data\cleaned.csv --trim-whitespace --drop-empty-rows --drop-duplicate-rows
csv-analyzer clean .\data\example.csv --output .\data\selected.csv --select-column id --select-column name
```

Use `--json` with `profile`, `analyze`, `validate`, or `clean` to write the
corresponding result to standard output as JSON. `run` writes its execution
report to the path provided by `--report`; the report's parent folder must
already exist.

Exit code `3` indicates sign-in failure or insufficient permissions. To keep
the account database in a project-specific location, set
`$env:CSV_ANALYZER_DB` before running the CLI.

## Current limitations

- CSV files are read fully into memory. Streaming and chunk processing are not
  implemented, so very large files may require substantial memory.
- CSV input currently supports UTF-8 and UTF-8 with a BOM; other encodings are
  not configurable.
- Validation currently checks missing cells, duplicate rows, required
  headers, and selected-column uniqueness. Type, range, pattern, and
  allowed-value rules are not yet implemented.
- The quality score currently uses completeness and exact-row uniqueness only;
  validity metrics, configurable weights, and before/after comparisons remain
  future work.
- Workflows support the existing processing steps and stop on the first
  failure. Versioning, publication, configurable continue-on-error behavior,
  and workflow management commands are not implemented.
- Maintainers can provision accounts, but password reset, account deactivation,
  and role changes are not available. A role cannot be changed through the
  application.
- The local SQLite database is not encrypted. Protect the file with the
  operating-system account permissions; audit-table protections are enforced
  by the application and SQLite triggers, not by a separate tamper-proof
  service.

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

Try the included workflow from the project root:

```powershell
New-Item -ItemType Directory -Force .\data\output, .\reports | Out-Null
csv-analyzer run .\examples\customer_workflow.json --report .\reports\customer_run.json
```

The workflow cleans the messy sample, validates the cleaned CSV, then analyzes
it. The CSV and JSON report are separate generated outputs. Choose a new report
path for each run and update the workflow's clean `output` path before rerunning;
existing CSVs and reports are protected from overwriting.
