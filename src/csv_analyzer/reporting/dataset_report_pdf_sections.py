from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Spacer

from csv_analyzer.reporting.dataset_report_pdf_layout import (
    _bullets,
    _display_score,
    _paragraph,
    _safe,
    _table,
)
from csv_analyzer.reporting.dataset_report_narrative import build_narrative
from csv_analyzer.reporting.pdf_charts import (
    build_correlation_heatmap,
    build_distribution_chart,
)


def _build_story(
    report: dict[str, object],
    styles: dict[str, ParagraphStyle],
) -> list[object]:
    execution = report["execution"]
    overview = report["overview"]
    quality = report["quality"]
    narrative = build_narrative(report)
    story: list[object] = [
        _paragraph("Dataset Analysis Report", styles["title"]),
        _paragraph(
            f"{_safe(execution['source_path'])}<br/>Generated: "
            f"{_safe(execution['generated_at'])}<br/>Execution: "
            f"{_safe(execution['execution_id'])}",
            styles["subtitle"],
        ),
        _paragraph("Executive summary", styles["heading"]),
        _table(
            [
                ("Measure", "Result"),
                ("Records", overview["row_count"]),
                ("Columns", overview["column_count"]),
                ("Exact duplicate rows", overview["duplicate_row_count"]),
                ("Rows with missing cells", overview["rows_with_missing_cells"]),
                ("Quality score", _display_score(quality["score"])),
                ("Validation", "Passed" if report["validation"]["is_valid"] else "Findings reported"),
            ],
            styles,
            widths=[82 * mm, 90 * mm],
        ),
        _paragraph("What the data shows", styles["heading"]),
    ]
    story.extend(_bullets(narrative["observations"], styles))
    story.append(_paragraph("Potential ways to use these results", styles["heading"]))
    story.extend(_bullets(narrative["potential_uses"], styles))
    story.append(_paragraph("Column-by-column analysis", styles["heading"]))
    story.append(
        _paragraph(
            _safe(report["presentation"]["column_selection_note"]),
            styles["body"],
        )
    )
    story.extend(_column_sections(report["columns"], styles))
    story.extend(_relationship_sections(report, styles))
    story.extend(_validation_sections(report["validation"], styles))
    story.extend(_methodology_section(report, styles))
    return story


def _column_sections(
    columns: list[dict[str, object]],
    styles: dict[str, ParagraphStyle],
) -> list[object]:
    story: list[object] = []
    for column in columns:
        story.append(_paragraph(_safe(column["name"]), styles["column"]))
        if column.get("analysis_role") in {"identifier", "constant"}:
            story.append(
                _paragraph(
                    "Excluded from measurement and relationship analysis: "
                    + _safe(column["analysis_note"]),
                    styles["body"],
                )
            )
            continue
        values = (
            ("Detected type", column["inferred_type"]),
            ("Present", column["present_count"]),
            ("Missing", f"{column['missing_count']} ({_display_score(column['missing_percentage'])}%)"),
            ("Distinct values", column["unique_count"]),
            ("Minimum", column.get("minimum")),
            ("Maximum", column.get("maximum")),
            ("Mean", column.get("mean")),
            ("Median", column.get("median")),
            ("Standard deviation", column.get("standard_deviation")),
            ("IQR outliers", len(column["outliers"])),
        )
        story.append(
            _table(
                [
                    ("Metric", "Value", "Metric", "Value"),
                    *[
                        (
                            values[index][0],
                            _display_score(values[index][1]),
                            values[index + 1][0],
                            _display_score(values[index + 1][1]),
                        )
                        for index in range(0, len(values), 2)
                    ],
                ],
                styles,
                 widths=[34 * mm, 46 * mm, 34 * mm, 52 * mm],
            )
        )
        chart = build_distribution_chart(column)
        if chart is not None:
            story.extend([Spacer(1, 3 * mm), chart, Spacer(1, 3 * mm)])
        frequencies = column["frequencies"]
        if frequencies and column["inferred_type"] in {"categorical", "text", "boolean"}:
            story.append(
                _table(
                    [
                        ("Value", "Count", "Share of present values"),
                        *[
                            (
                                item["value"],
                                item["count"],
                                f"{item['percentage']:.1f}%",
                            )
                            for item in frequencies[:8]
                        ],
                    ],
                    styles,
                    widths=[85 * mm, 35 * mm, 50 * mm],
                )
            )
    if not columns:
        story.append(
            _paragraph(
                "No columns were selected for detailed analysis.",
                styles["body"],
            )
        )
    return story


def _relationship_sections(
    report: dict[str, object],
    styles: dict[str, ParagraphStyle],
) -> list[object]:
    correlations = report["analysis"]["correlations"]
    story: list[object] = [_paragraph("Relationships between numeric fields", styles["heading"])]
    heatmap = build_correlation_heatmap(report["columns"], correlations)
    if heatmap is not None:
        story.extend([heatmap, Spacer(1, 4 * mm)])
        story.append(
            _paragraph(
                "Heatmap colors: blue indicates positive association, red "
                "indicates negative association, and stronger color indicates "
                "a larger absolute correlation.",
                styles["body"],
            )
        )
    if not correlations:
        story.append(_paragraph("No numeric column pairs were available.", styles["body"]))
        return story
    story.append(
        _table(
            [
                ("Field A", "Field B", "Pearson r", "Status"),
                *[
                    (
                        item["left_column"],
                        item["right_column"],
                        _format_correlation(item["pearson_r"]),
                        item["status"],
                    )
                    for item in correlations
                ],
            ],
            styles,
            widths=[48 * mm, 48 * mm, 32 * mm, 40 * mm],
        )
    )
    story.append(
        _paragraph(
            "Pearson correlation describes overall linear association only. "
            "It does not show that one field causes changes in another; "
            "relationships can differ across categories or subgroups.",
            styles["body"],
        )
    )
    return story


def _format_correlation(value: object) -> str:
    if not isinstance(value, (int, float)):
        return "Undefined"
    return f"{value:.3f}"


def _validation_sections(
    validation: dict[str, object],
    styles: dict[str, ParagraphStyle],
) -> list[object]:
    story: list[object] = [
        _paragraph("Validation and records to review", styles["heading"]),
        _paragraph(
            f"Passed records: {_display_score(validation['passed_record_count'])}; "
            f"records with findings: {_display_score(validation['failed_record_count'])}; "
            f"dataset-level findings: {validation['global_failure_count']}.",
            styles["body"],
        ),
    ]
    rules = validation["executed_rules"]
    if rules:
        story.append(
            _table(
                [
                    ("Rule", "Column", "Status", "Issues"),
                    *[
                        (
                            item["rule_code"],
                            item.get("column") or "—",
                            item["status"],
                            item["issue_count"],
                        )
                        for item in rules
                    ],
                ],
                styles,
                widths=[50 * mm, 45 * mm, 32 * mm, 40 * mm],
            )
        )
    findings = validation["findings"]
    if findings:
        story.append(_paragraph("Sample findings (up to 40)", styles["column"]))
        story.append(
            _table(
                [
                    ("Row", "Column", "Rule", "Reason"),
                    *[
                        (
                            _display_score(item.get("row_number")),
                            item.get("column") or "—",
                            item["rule_code"],
                            item["reason"],
                        )
                        for item in findings[:40]
                    ],
                ],
                styles,
                widths=[18 * mm, 38 * mm, 45 * mm, 68 * mm],
            )
        )
        if len(findings) > 40:
            story.append(
                _paragraph(
                    f"{len(findings) - 40} additional findings are available in "
                    "validation_findings.csv and report.json.",
                    styles["body"],
                )
            )
    return story


def _methodology_section(
    report: dict[str, object],
    styles: dict[str, ParagraphStyle],
) -> list[object]:
    quality = report["quality"]
    return [
        _paragraph("Method and limitations", styles["heading"]),
        _paragraph(_safe(quality["methodology"]), styles["body"]),
        _paragraph(
            "Numeric distribution diagrams are drawn as vector bars in this PDF. "
            "Numeric outliers use the 1.5×IQR rule; this flags values for review, "
            "not values proven to be wrong. Category diagrams show up to eight "
            "most frequent values. Date ranges show coverage, not a time trend. "
            "The application does not infer a business domain, intent, or causation "
            "from column names or values.",
            styles["body"],
        ),
        _paragraph(
            "See report.json and the CSV exports for complete statistics, row "
            "details, frequencies, and workflow history.",
            styles["body"],
        ),
    ]
