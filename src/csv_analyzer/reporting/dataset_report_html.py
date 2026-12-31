import json
from pathlib import Path

from csv_analyzer.reporting.dataset_report_html_sections import (
    _charts_html,
    _column_table,
    _correlation_table,
    _transformation_html,
    _validation_rules_table,
    _validation_table,
    _workflow_html,
)
from csv_analyzer.reporting.report_formatting import _display, _escape


def _write_html(path: Path, report: dict[str, object]) -> None:
    overview = report["overview"]
    quality = report["quality"]
    nav = (
        '<nav><a href="#overview">Overview</a> · '
        '<a href="#quality">Quality</a> · '
        '<a href="#columns">Columns</a> · '
        '<a href="#validation">Validation</a> · '
        '<a href="#processing">Processing</a> · '
        '<a href="#insights">Insights</a> · '
        '<a href="#exports">Downloads</a></nav>'
    )
    sections = [
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">",
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>Dataset report - {_escape(Path(str(report['execution']['source_path'])).name)}</title>",
        "<style>",
        "body{font:16px/1.5 system-ui,sans-serif;max-width:1200px;margin:auto;padding:1rem;color:#18212b;background:#f7f9fb}",
        "nav{position:sticky;top:0;background:#fff;padding:1rem;border:1px solid #d6dde5;z-index:2}",
        "section{background:#fff;margin:1rem 0;padding:1rem;border:1px solid #d6dde5;border-radius:.5rem;scroll-margin-top:5rem}",
        "table{border-collapse:collapse;width:100%;display:block;overflow-x:auto}th,td{border:1px solid #d6dde5;padding:.45rem;text-align:left;vertical-align:top}th{background:#edf2f7}",
        ".score{font-size:2rem;font-weight:700}.muted{color:#536273}.warn{color:#8a3b00}.bar{height:.65rem;background:#176b87}",
        "code{overflow-wrap:anywhere}pre{white-space:pre-wrap;overflow-wrap:anywhere}",
        "</style></head><body>",
        f"<h1>Dataset report: {_escape(Path(str(report['execution']['source_path'])).name)}</h1>",
        nav,
        '<section id="overview"><h2>Dataset overview</h2>',
        f"<p><b>Execution ID:</b> <code>{_escape(report['execution']['execution_id'])}</code></p>",
        f"<p><b>Source:</b> <code>{_escape(report['execution']['source_path'])}</code></p>",
        f"<p><b>Generated:</b> {_escape(report['execution']['generated_at'])}</p>",
        f"<p>{overview['row_count']} rows × {overview['column_count']} columns; "
        f"approx. {overview['memory_usage_bytes']:,} bytes in memory; "
        f"{overview['data_size_bytes_utf8']:,} UTF-8 data bytes.</p>",
        f"<p class=\"muted\">{_escape(overview['memory_usage_note'])}</p>",
        f"<p>Inferred types: {_escape(json.dumps(overview['inferred_types'], ensure_ascii=False))}</p>",
        "</section>",
        '<section id="quality"><h2>Data quality</h2>',
        f"<p class=\"score\">{_escape(_display(quality['score']))}/100</p>",
        f"<p>Completeness: {_escape(_display(quality['completeness']))}% · "
        f"Validity: {_escape(_display(quality['validity']))}% · "
        f"Uniqueness: {_escape(_display(quality['uniqueness']))}%</p>",
        f"<p>{_escape(quality['methodology'])}</p>",
        f"<p>{_escape(quality.get('explanation', 'Score unavailable for this dataset.'))}</p>",
        "</section>",
        '<section id="columns"><h2>Column analysis</h2>',
        f"<p>{_escape(report['presentation']['column_selection_note'])}</p>",
        _column_table(report["columns"]),
        _charts_html(report["columns"]),
        "</section>",
        '<section id="validation"><h2>Validation results</h2>',
        f"<p>Passed records: {_escape(_display(report['validation']['passed_record_count']))} "
        f"({_escape(_display(report['validation']['passed_record_percentage']))}%). "
        f"Failed records: {_escape(_display(report['validation']['failed_record_count']))} "
        f"({_escape(_display(report['validation']['failed_record_percentage']))}%).</p>",
        f"<p>{_escape(report['validation']['note'])}</p>",
        _validation_rules_table(report["validation"]["executed_rules"]),
        _validation_table(report["validation"]),
        "</section>",
        '<section id="processing"><h2>Processing history and comparison</h2>',
        _workflow_html(report["execution"]),
        _transformation_html(report["transformations"]),
        "</section>",
        '<section id="insights"><h2>Findings and next steps</h2><ul>',
        "".join(f"<li>{_escape(item)}</li>" for item in report["analysis"]["insights"]),
        "</ul>",
        _correlation_table(report["analysis"]["correlations"]),
        "</section>",
        '<section id="exports"><h2>Complete exports</h2><ul>',
        *[
            f'<li><a href="{name}">{name}</a></li>'
            for name in (
                "report.pdf",
                "summary.md",
                "report.json",
                "columns.csv",
                "frequencies.csv",
                "outliers.csv",
                "validation_findings.csv",
                "validation_rules.csv",
                "correlations.csv",
                "operations.csv",
                "value_differences.csv",
                "audit_history.csv",
                "rows.csv",
            )
        ],
        "</ul><p>Large record-level details are in the downloadable CSV/JSON files.</p></section>",
        "</body></html>",
    ]
    path.write_text("\n".join(sections), encoding="utf-8")

