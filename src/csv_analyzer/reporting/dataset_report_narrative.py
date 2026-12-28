from csv_analyzer.reporting.report_formatting import _display


def build_narrative(report: dict[str, object]) -> dict[str, list[str]]:
    overview = report["overview"]
    columns = report["columns"]
    validation = report["validation"]
    quality = report["quality"]
    observations: list[str] = []
    uses: list[str] = []

    observations.append(
        f"The dataset contains {overview['row_count']} records across "
        f"{overview['column_count']} columns."
    )
    if overview["row_count"] == 0:
        observations.append(
            "There are no data records, so distribution patterns and "
            "record-level quality cannot be assessed."
        )

    missing_cells = sum(column["missing_count"] for column in columns)
    if missing_cells:
        observations.append(
            f"{missing_cells} missing cell(s) were found. Review the affected "
            "columns before using analyses that require complete values."
        )
    else:
        observations.append("No blank cells were detected in the analyzed rows.")

    if overview["duplicate_row_count"]:
        observations.append(
            f"{overview['duplicate_row_count']} exact duplicate row(s) were "
            "detected; determine whether repeated records are expected."
        )
    if quality["score"] is not None:
        observations.append(
            f"The project quality score is {quality['score']:.1f}/100. It "
            "summarizes the reported completeness, validity, and row uniqueness "
            "checks; it is not a universal quality rating."
        )
    if validation["failed_record_count"]:
        observations.append(
            f"{validation['failed_record_count']} record(s) had at least one "
            "reported validation finding. See the findings section for details."
        )
    if validation["global_failure_count"]:
        observations.append(
            f"{validation['global_failure_count']} validation issue(s) apply "
            "to the dataset header rather than an individual record."
        )

    for column in columns:
        if column.get("analysis_role") in {"identifier", "constant"}:
            continue
        name = str(column["name"])
        kind = column["inferred_type"]
        missing = column["missing_count"]
        if missing:
            observations.append(
                f"'{name}' is missing {missing} of {overview['row_count']} "
                f"values ({_display(column['missing_percentage'])}%)."
            )
        if column["outliers"]:
            observations.append(
                f"'{name}' has {len(column['outliers'])} values outside the "
                "1.5×IQR range. These are review candidates, not automatic errors."
            )
        if kind in {"integer", "number"} and column.get("statistics_status") == "available":
            observations.append(
                f"'{name}' ranges from {_display(column.get('minimum'))} to "
                f"{_display(column.get('maximum'))}; its median is "
                f"{_display(column.get('median'))} and mean is "
                f"{_display(column.get('mean'))}."
            )
            mean = column.get("mean")
            median = column.get("median")
            if isinstance(mean, (int, float)) and isinstance(median, (int, float)):
                if mean > median:
                    observations.append(
                        f"'{name}' has a mean above its median; inspect its "
                        "distribution for high-side values that may influence "
                        "the average."
                    )
                elif mean < median:
                    observations.append(
                        f"'{name}' has a mean below its median; inspect its "
                        "distribution for low-side values that may influence "
                        "the average."
                    )
            uses.append(
                f"'{name}' can support range, typical-value, and variation "
                "checks if it represents a measurable quantity."
            )
        elif kind == "date":
            observations.append(
                f"'{name}' spans {_display(column.get('minimum'))} through "
                f"{_display(column.get('maximum'))} "
                f"({_display(column.get('date_span_days'))} day(s)). This "
                "describes coverage, not a time trend."
            )
            uses.append(
                f"'{name}' can establish the time coverage for follow-up "
                "period-based analysis."
            )
        elif kind in {"categorical", "text", "boolean"}:
            frequencies = column["frequencies"]
            if frequencies:
                top = frequencies[0]
                share = (
                    top["count"] * 100 / column["present_count"]
                    if column["present_count"]
                    else 0
                )
                observations.append(
                    f"'{name}' has {column['unique_count']} distinct "
                    f"nonblank value(s); its most frequent value is "
                    f"'{top['value']}' ({top['count']} record(s), {share:.1f}%)."
                )
            uses.append(
                f"'{name}' can help describe category mix or recurring values; "
                "confirm that categories have consistent meaning before grouping."
            )
        elif kind == "mixed":
            observations.append(
                f"'{name}' contains mixed value types, so numeric/date "
                "aggregates were withheld until the values are standardized."
            )
            uses.append(
                f"Standardizing '{name}' may make later summaries more reliable."
            )

    for item in report["analysis"]["correlations"]:
        correlation = item["pearson_r"]
        if correlation is not None and abs(correlation) >= 0.7:
            direction = "positive" if correlation > 0 else "negative"
            observations.append(
                f"'{item['left_column']}' and '{item['right_column']}' show a "
                f"strong {direction} linear association (r={correlation:.2f}). "
                "This is an overall pattern, may vary across subgroups, and "
                "does not establish cause and effect."
            )

    if not uses:
        uses.append(
            "The available fields do not have enough recognized structure for "
            "a field-specific suggestion. Use the profile and validation details "
            "to decide what domain questions are appropriate."
        )
    return {"observations": observations, "potential_uses": uses}
