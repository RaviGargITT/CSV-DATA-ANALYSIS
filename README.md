# CSV Data Analysis & Reporting Platform

A local Python command-line application for inspecting, validating, cleaning,
and analyzing CSV and Excel `.xlsx` files, then producing traceable reports.
Source files are read-only by default; derived data and reports will be written
separately.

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
   Markdown summaries, full JSON/CSV analysis, processing, and audit details.

## Implemented

Steps 1 through 9 are in place. The data commands accept CSV files encoded as
UTF-8 (also accepting a UTF-8 BOM) and Excel `.xlsx` workbooks. For workbooks,
the active worksheet is read; formulas require a saved cached result, and Excel
error cells are rejected with a cell-specific message. Headers and row widths
are checked. Files that contain known PDF, ZIP/workbook, JSON, HTML/XML/SVG, or
binary signatures are rejected as non-CSV input. Header-only files and files
with no nonblank data values are rejected. A structurally valid one-column
text dataset is still accepted; without a domain schema the app cannot decide
whether arbitrary cell values are meaningful for a particular business task.
The `profile` command displays:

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
Report bundles include the full analyzed row snapshot and may include cell
values in validation findings; store and share them as sensitive data.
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
They remain listed with the reason for exclusion in the complete machine-readable
results. Sequential-number detection is a heuristic, so review the report's
classification when a sequence might represent a real measurement. Human-readable
PDF, HTML, and Markdown reports show at most 25 useful, non-identifier and
non-constant columns. Selection prioritizes completeness, recognized field type,
and useful value diversity, weighted 55%, 30%, and 15%; near-unique
text/category fields are ranked lower.
The reports state how many columns are shown. `report.json`, `columns.csv`, and
`correlations.csv` retain complete results for every column. The HTML shows a
bounded number of validation findings; CSV and JSON exports retain the complete
details.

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
csv-analyzer report .\path\to\workbook.xlsx --output-dir .\reports\workbook_analysis
csv-analyzer run .\examples\customer_workflow.json --report .\reports\customer_run.json --detailed-report-dir .\reports\customer_details
```

Open the generated PDF with:

```powershell
Start-Process .\reports\customer_analysis_demo\report.pdf
```

The PDF explains what the data shows and suggests general ways to use the
results. Open `report.html` for a navigable version and links to the complete
exports. For your own CSV or `.xlsx` workbook, replace the example input path
with its path; workbook analysis uses its active worksheet. Report output
directories must be new.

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

On an interactive Windows console, password entry displays one `*` per
character; the entered password itself is not printed. The three roles are:

- **Operator:** profile, analyze, validate, generate reports, clean data, run
  workflows, and view their own audit history.
- **Reviewer:** profile, analyze, validate, generate reports, and view audit
  history for all users. Reviewers cannot clean data, run workflows, or manage users.
- **Maintainer:** all supported actions, including creating accounts and viewing
  all users' audit history.

The initial `setup` account is a Maintainer. A Maintainer assigns a role when
creating an account, for example:

```powershell
csv-analyzer user add analyst1 --role operator
csv-analyzer user add reviewer1 --role reviewer
```

Each CLI command signs in and ends its session when the command completes. To
use a different account, enter that account's username at the next sign-in
prompt. Roles belong to accounts; there is currently no command to change an
existing account's role, so a Maintainer must create an account with the desired
role.

| Capability | Operator | Maintainer | Reviewer |
| --- | --- | --- | --- |
| Profile, analyze, validate | Yes | Yes | Yes |
| Generate detailed reports | Yes | Yes | Yes |
| Clean data and run workflows | Yes | Yes | No |
| Add user accounts | No | Yes | No |
| View own audit history | Yes | Yes | Yes |
| View all users' audit history | No | Yes | Yes |

Permissions are checked in application services, not just in the CLI. Protected
actions and access denials are recorded in a local append-only audit table;
the application provides no way to edit or delete those events. Audit details
avoid CSV cell contents. The SQLite database should still be protected as a
local file by the operating system.

Step 9 adds end-to-end regression tests and documents current behavior and
limitations. Run all tests with `python -m pytest`.

## Architecture & Design Decisions

### Folder and code organization

The project uses a **layered architecture** with presentation, application,
domain, infrastructure, and reporting boundaries:

- `presentation/` contains the argparse CLI, output formatting, and masked
  password input.
- `application/` contains use-case orchestration and authentication/authorization
  checks.
- `domain/` contains the data, role, profile, analysis, validation, cleaning,
  and workflow rules.
- `infrastructure/` contains CSV/XLSX readers, CSV writing, SQLite accounts,
  password hashing, audit storage, and workflow file loading.
- `reporting/` contains HTML, PDF, Markdown, JSON/CSV export, chart, and
  narrative generation.

This layering keeps file formats, permissions, and external libraries outside
the core rules and makes the same behavior reusable by CLI and tests. Unit
tests cover domain rules and edge cases; integration tests cover CLI flows,
roles, reports, and workflows.

### Key technology choices

- **Python 3.11+** provides a portable local CLI, dataclasses, and standard
  library support without a server deployment requirement.
- **argparse** keeps commands and options explicit and avoids a heavier CLI
  framework for this local application.
- **SQLite** provides durable local accounts and append-only audit history with
  no separate database process; it is a better fit than PostgreSQL/MySQL for
  zero-config single-user and small-team use.
- **PBKDF2-HMAC-SHA256** provides a standard library-only salted password
  verifier. It avoids storing plain passwords while keeping dependencies low.
- **openpyxl** is used for `.xlsx` reading because it supports workbook sheets,
  formulas, cells, and formula-error metadata. It is not used for source-file
  modification.
- **ReportLab** generates printable vector-based PDFs and vector charts without
  requiring a web/browser rendering service.
- **pytest** provides isolated unit and CLI integration coverage with temporary
  files and databases.

### AI steering and implementation decisions

The AI was directed to follow a layered structure rather than placing parsing,
authorization, analysis, and PDF generation in the CLI. It was also instructed
to split large report/CLI modules by responsibility and keep source modules near
the project guideline of roughly 300 lines. This became especially important
when the detailed report grew; the implementation was separated into builders,
statistics, quality, validation, selection, charts, HTML/PDF/Markdown writers,
and export modules instead of retaining one large report implementation.

The initial master prompt established the whole project behavior: build a
generic local CSV/XLSX analysis CLI that profiles, validates, cleans, analyzes,
runs workflows, enforces local role-based accounts, and exports traceable PDF,
HTML, Markdown, JSON, and CSV reports. It also required clean-code structure,
focused tests, actionable errors, and README setup instructions.

```text
Create and review a Python CSV data-analysis CLI project using clean-code and
layered architecture principles. Add profile, validate, clean, analyze, run-
workflow, and detailed-report capabilities; support generic CSV and Excel data;
exclude identifiers and constants from measurement analysis; produce accurate
PDF/HTML/Markdown/JSON/CSV reports with charts; add local role-based account,
password masking, permission, and audit functionality; handle difficult and
invalid inputs without tracebacks; keep modules focused and reasonably sized;
add unit and integration tests; and document setup, roles, usage, limitations,
and architecture.
```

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

Keep the virtual environment active when using `csv-analyzer`, so the project
uses its installed Excel and PDF dependencies. If you do not activate it, run
the command with `.\.venv\Scripts\csv-analyzer.exe`.

Create the initial Maintainer account once, then sign in whenever the CLI
prompts. Passwords are entered through a hidden prompt:

```powershell
csv-analyzer setup
```

### Complete analysis run

Run these commands from the project root. Replace the sample path with your
CSV or `.xlsx` file. Create the initial account only once per local database;
each protected command prompts you to sign in.

```powershell
New-Item -ItemType Directory -Force .\reports | Out-Null
csv-analyzer profile "C:\path\to\your_file.xlsx"
csv-analyzer analyze "C:\path\to\your_file.xlsx"
csv-analyzer report "C:\path\to\your_file.xlsx" --output-dir .\reports\analysis_01
Start-Process .\reports\analysis_01\report.pdf
```

`profile` shows structure and basic statistics; `analyze` adds numeric
summaries and a quality score; `report` produces the detailed PDF, HTML,
Markdown, JSON, CSV exports, and selected charts. Open `report.html` for a
browsable report. The output folder must not already exist. For `.xlsx`, the
active worksheet is analyzed. In a wide workbook, human-readable reports show
up to 25 selected columns while machine-readable exports keep all columns.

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

- Datasets are fully loaded into memory for analysis. Streaming and chunk
  processing are not implemented, so very large files may require substantial
  memory.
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
- Detailed reports also load the complete dataset into memory. Grouped summaries,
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
