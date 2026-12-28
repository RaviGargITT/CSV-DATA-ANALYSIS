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
9. **Generate detailed dataset reports** — export navigable HTML and complete
   Markdown, JSON, CSV, processing, and audit details.

## Implemented

Steps 1 through 9 are in place. The `profile` command reads a CSV as UTF-8 (also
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

The `report` command analyzes one dataset and writes a new report directory
containing a navigable `report.html`, printable `report.pdf`, `summary.md`,
strict-JSON `report.json`, and complete CSV exports for columns, frequencies,
outliers, validation rule outcomes and findings, correlations, workflow
operations, value differences, audit history, and the analyzed row snapshot.
The PDF explains dataset-level and column-level findings, suggests generic
follow-up uses based on detected field types, and draws numeric/category
distributions as vector charts rather than raster images. It does not infer a
business domain or claim that a correlation is causal. Numeric columns include
population standard deviation, interpolated percentiles, histograms, and IQR
outlier row references. Date columns report their range; mixed columns are
marked and do not receive misleading numeric summaries. Numeric column pairs
include Pearson correlation when defined; the PDF also shows these results as
a color-coded heatmap. Columns named like identifiers (for example `id`,
`customer_id`, or `recordKey`), unique sequential integer columns, and
constant-valued columns are excluded from measurement charts and correlations.
They remain listed with the reason for exclusion. Sequential-number detection
is a heuristic, so review the report's classification when a sequence might
represent a real measurement. The HTML shows a bounded number of validation
findings; CSV and JSON exports retain the complete details.

The report quality metric is the equal-weight average of completeness,
record-level validity, and exact-row uniqueness. Its formula and the
implemented checks are included in each report. Global header failures are
shown separately and do not incorrectly mark every data row as failed.
Workflow reports can include processing step durations, validation, cleaning
summaries, a before/after quality snapshot, value-level row differences, actor
metadata, and available audit history. Unmatched rows are labeled
`removed_or_modified` or `added_or_modified`: without a stable key, the report
does not guess which kind of change occurred. Grouped summaries are not
available in the current pipeline.

Generate a report independently, or request a detailed bundle with a workflow:

```powershell
csv-analyzer report .\examples\customers_messy.csv --output-dir .\reports\customer_analysis_demo --required-column customer_id --unique-column customer_id
csv-analyzer run .\examples\customer_workflow.json --report .\reports\customer_run.json --detailed-report-dir .\reports\customer_details
```

Open the generated PDF with:

```powershell
Start-Process .\reports\customer_analysis_demo\report.pdf
```

The PDF explains what the data shows and suggests general ways to use the
results. Open `report.html` for a navigable version and links to the complete
exports. For your own CSV, replace the example input path with its path; report
output directories must be new.

The parent directory must already exist, and output directories must be new.
`report` also accepts `--workflow-report` to associate an existing workflow
execution JSON with a dataset snapshot.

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
| Generate detailed reports | Yes | Yes | Yes |
| Clean data and run workflows | Yes | Yes | No |
| Add user accounts | No | Yes | No |
| View own audit history | Yes | Yes | Yes |
| View all users' audit history | No | Yes | No |

Permissions are checked in application services, not just in the CLI. Protected
actions and access denials are recorded in a local append-only audit table;
the application provides no way to edit or delete those events. Audit details
avoid CSV cell contents. The SQLite database should still be protected as a
local file by the operating system.

Step 9 adds end-to-end regression tests and documents current behavior and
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
│       └── reporting/         # Workflow and detailed dataset reports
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
- The `analyze` command's quality score uses completeness and exact-row
  uniqueness. The detailed-report score additionally uses the findings of the
  validation rules that ran. These are project indicators, not universal data
  quality standards; configurable weights and domain-specific rules are not
  implemented.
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
- Detailed reports also load the complete CSV into memory. Grouped summaries,
  configurable correlation thresholds, and stable-key record matching are not
  implemented.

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
