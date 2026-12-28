from pathlib import Path

from csv_analyzer.reporting.report_formatting import _display, _markdown_cell


def _write_markdown(path: Path, report: dict[str, object]) -> None:
    overview = report["overview"]
    quality = report["quality"]
    lines = [
        f"# Dataset report: {Path(str(report['execution']['source_path'])).name}",
        "",
        f"- Execution ID: `{report['execution']['execution_id']}`",
        f"- Generated: {report['execution']['generated_at']}",
        f"- Source: `{report['execution']['source_path']}`",
        f"- Dimensions: {overview['row_count']} rows × {overview['column_count']} columns",
        f"- Approximate loaded memory: {overview['memory_usage_bytes']} bytes",
        f"- Quality score: {_display(quality['score'])}",
        "",
        "## Quality components",
        "",
        f"- Completeness: {_display(quality['completeness'])}",
        f"- Validity: {_display(quality['validity'])}",
        f"- Uniqueness: {_display(quality['uniqueness'])}",
        f"- Method: {quality['methodology']}",
        "",
        "## Column findings",
        "",
        report["presentation"]["column_selection_note"],
        "",
        "| Column | Type | Missing | Unique | Mean | Median | Outliers |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for column in report["columns"]:
        lines.append(
            f"| {_markdown_cell(column['name'])} | {column['inferred_type']} | "
            f"{column['missing_count']} | {column['unique_count']} | "
            f"{_display(column.get('mean'))} | {_display(column.get('median'))} | "
            f"{len(column['outliers'])} |"
        )
    lines.extend(["", "## Insights", ""])
    lines.extend(f"- {insight}" for insight in report["analysis"]["insights"])
    lines.extend(
        [
            "",
            "## Validation",
            "",
            f"- Passed records: {_display(report['validation']['passed_record_count'])}",
            f"- Failed records: {_display(report['validation']['failed_record_count'])}",
            "",
            "| Workflow step | Rule | Column | Status | Issues |",
            "| ---: | --- | --- | --- | ---: |",
        ]
    )
    for rule in report["validation"]["executed_rules"]:
        lines.append(
            f"| {_display(rule.get('workflow_step'))} | "
            f"{_markdown_cell(rule['rule_code'])} | "
            f"{_markdown_cell(_display(rule['column']))} | "
            f"{rule['status']} | {rule['issue_count']} |"
        )
    lines.extend(
        [
            "",
            "Full record findings are in `validation_findings.csv`.",
            "",
            "## Exports",
            "",
            "- Detailed machine-readable report: `report.json`",
            "- Printable analysis and interpretation: `report.pdf`",
            "- Complete column statistics: `columns.csv`",
            "- Complete value frequencies: `frequencies.csv`",
            "- Complete outlier records: `outliers.csv`",
            "- Validation rule outcomes: `validation_rules.csv`",
            "- Complete validation findings: `validation_findings.csv`",
            "- Correlations: `correlations.csv`",
            "- Processing value differences: `value_differences.csv`",
            "- Dataset snapshot: `rows.csv`",
            "",
            "## Processing history",
            "",
            f"- Workflow: {_markdown_cell(_display(report['execution']['workflow_name']))}",
            f"- Status: {_markdown_cell(_display(report['execution']['workflow_status']))}",
            f"- Actor: {_markdown_cell(_display(report['execution']['actor_username']))} "
            f"({_markdown_cell(_display(report['execution']['actor_role']))})",
            f"- Steps: {len(report['execution']['workflow_steps'])}",
            f"- Cleaning operations: {len(report['transformations']['operations'])}",
            f"- Audit events included: {len(report['audit_history'])}",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

