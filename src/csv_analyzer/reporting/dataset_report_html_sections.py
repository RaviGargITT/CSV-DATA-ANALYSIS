import json

from csv_analyzer.reporting.report_formatting import _display, _escape

_HTML_ROW_LIMIT = 200


def _column_table(columns: list[dict[str, object]]) -> str:
    headings = (
        "Column", "Type", "Present", "Missing", "Missing %", "Unique",
        "Duplicate values", "Mean", "Median", "Mode", "Std dev", "Min", "Max",
        "P25", "P75", "Outliers", "Analysis role", "Analysis note",
    )
    rows = []
    for column in columns:
        percentiles = column.get("percentiles", {})
        rows.append(
            "<tr>"
            + "".join(
                f"<td>{_escape(_display(value))}</td>"
                for value in (
                    column["name"],
                    column["inferred_type"],
                    column["present_count"],
                    column["missing_count"],
                    column["missing_percentage"],
                    column["unique_count"],
                    column["duplicate_value_count"],
                    column.get("mean"),
                    column.get("median"),
                    ", ".join(str(item["value"]) for item in column["mode"]),
                    column.get("standard_deviation"),
                    column.get("minimum"),
                    column.get("maximum"),
                    percentiles.get("25"),
                    percentiles.get("75"),
                    len(column["outliers"]),
                    column["analysis_role"],
                    column.get("analysis_note"),
                )
            )
            + "</tr>"
        )
    return _html_table(headings, rows)



def _validation_table(validation: dict[str, object]) -> str:
    findings = validation["findings"]
    shown = findings[:_HTML_ROW_LIMIT]
    rows = [
        "<tr>"
        + "".join(
            f"<td>{_escape(_display(value))}</td>"
            for value in (
                item["rule_code"],
                item.get("workflow_step"),
                item["row_number"],
                item["column"],
                item["value"],
                item["reason"],
            )
        )
        + "</tr>"
        for item in shown
    ]
    note = ""
    if len(findings) > len(shown):
        note = (
            f"<p>Showing {len(shown)} of {len(findings)} findings here. "
            "Download validation_findings.csv for all details.</p>"
        )
    return note + _html_table(
        ("Rule", "Workflow step", "Data row", "Column", "Value", "Reason"),
        rows,
    )



def _validation_rules_table(rules: list[dict[str, object]]) -> str:
    rows = [
        "<tr>"
        + "".join(
            f"<td>{_escape(_display(rule.get(key)))}</td>"
            for key in (
                "workflow_step",
                "source_path",
                "rule_code",
                "column",
                "status",
                "issue_count",
                "issue_percentage_of_rows",
                "message",
            )
        )
        + "</tr>"
        for rule in rules
    ]
    return "<h3>Executed rule outcomes</h3>" + _html_table(
        (
            "Workflow step",
            "Source",
            "Rule",
            "Column",
            "Status",
            "Issue count",
            "Issue % of rows",
            "Message",
        ),
        rows,
    )



def _workflow_html(execution: dict[str, object]) -> str:
    if not execution["workflow_steps"]:
        return "<p>No workflow execution was supplied.</p>"
    rows = [
        "<tr>"
        + "".join(
            f"<td>{_escape(_display(step.get(key)))}</td>"
            for key in (
                "number",
                "operation",
                "status",
                "input_path",
                "output_path",
                "elapsed_seconds",
                "error",
            )
        )
        + "</tr>"
        for step in execution["workflow_steps"]
    ]
    return (
        f"<p>Workflow status: {_escape(_display(execution['workflow_status']))}; "
        f"actor: {_escape(_display(execution.get('actor_username')))} "
        f"({_escape(_display(execution.get('actor_role')))})</p>"
        + _html_table(
        ("Step", "Operation", "Status", "Input", "Output", "Elapsed seconds", "Error"),
        rows,
        )
    )



def _transformation_html(transformations: dict[str, object]) -> str:
    operations = transformations["operations"]
    if not operations:
        return "<p>No cleaning/transformation history was supplied.</p>"
    return (
        "<h3>Cleaning operations</h3><pre>"
        + _escape(json.dumps(operations, indent=2, ensure_ascii=False))
        + "</pre><h3>Before / after quality</h3><pre>"
        + _escape(json.dumps(transformations["before_after"], indent=2, ensure_ascii=False))
        + "</pre><p>"
        + _escape(transformations["note"])
        + "</p>"
    )



def _correlation_table(correlations: list[dict[str, object]]) -> str:
    rows = [
        "<tr>"
        + "".join(
            f"<td>{_escape(_display(item.get(key)))}</td>"
            for key in ("left_column", "right_column", "pearson_r", "status", "note")
        )
        + "</tr>"
        for item in correlations
    ]
    if not rows:
        return "<p>No numeric column pairs are available for correlation analysis.</p>"
    return "<h3>Numeric relationships</h3>" + _html_table(
        ("Column A", "Column B", "Pearson r", "Status", "Interpretation"),
        rows,
    )



def _html_table(headings: tuple[str, ...], rows: list[str]) -> str:
    header = "<tr>" + "".join(f"<th>{_escape(item)}</th>" for item in headings) + "</tr>"
    if not rows:
        rows = [f'<tr><td colspan="{len(headings)}">No records.</td></tr>']
    return "<table><thead>" + header + "</thead><tbody>" + "".join(rows) + "</tbody></table>"



def _charts_html(columns: list[dict[str, object]]) -> str:
    figures = []
    for index, column in enumerate(columns, start=1):
        if column.get("histogram"):
            label = f"{column['name']} numeric distribution"
            figures.append(
                f'<figure><figcaption>{_escape(label)}</figcaption>'
                f'<img src="charts/column-{index:03d}.svg" '
                f'alt="{_escape(label)}"></figure>'
            )
        elif column["inferred_type"] in {"categorical", "text", "boolean"} and column["frequencies"]:
            label = f"{column['name']} most common values"
            figures.append(
                f'<figure><figcaption>{_escape(label)}</figcaption>'
                f'<img src="charts/column-{index:03d}.svg" '
                f'alt="{_escape(label)}"></figure>'
            )
    return "".join(figures) if figures else "<p>No chartable columns.</p>"

