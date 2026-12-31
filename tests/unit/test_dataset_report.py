import json
import math

from csv_analyzer.reporting.dataset_report import generate_dataset_report
from csv_analyzer.reporting.dataset_report_narrative import build_narrative
from csv_analyzer.reporting.dataset_report_pdf import write_pdf_report
from csv_analyzer.reporting.pdf_charts import (
    build_correlation_heatmap,
    build_distribution_chart,
)


def test_report_includes_statistics_outliers_and_all_validation_rules(tmp_path) -> None:
    source = tmp_path / "input.csv"
    source.write_text(
        "amount,category\n1,A\n2,A\n3,B\n100,B\n",
        encoding="utf-8",
    )
    output = tmp_path / "report"

    report = generate_dataset_report(
        source,
        output,
        required_columns=("id",),
        unique_columns=("category",),
    )

    amount = report["columns"][0]
    assert amount["mean"] == 26.5
    assert amount["median"] == 2.5
    assert [item["row_number"] for item in amount["outliers"]] == [4]
    rule_statuses = {
        (rule["rule_code"], rule["column"]): rule["status"]
        for rule in report["validation"]["executed_rules"]
    }
    assert rule_statuses[("missing_values", "amount")] == "passed"
    assert rule_statuses[("missing_required_column", "id")] == "failed"
    assert rule_statuses[("duplicate_values", "category")] == "failed"
    assert (output / "outliers.csv").is_file()
    assert (output / "frequencies.csv").is_file()
    assert (output / "validation_findings.csv").is_file()
    assert (output / "charts" / "column-001.svg").is_file()
    assert (output / "charts" / "column-002.svg").is_file()
    assert (output / "rows.csv").read_text(encoding="utf-8").splitlines()[0] == (
        "data_row_number,amount,category"
    )


def test_global_header_failure_does_not_mark_data_records_failed(tmp_path) -> None:
    source = tmp_path / "input.csv"
    source.write_text("name\nAri\nBea\n", encoding="utf-8")

    report = generate_dataset_report(
        source,
        tmp_path / "report",
        required_columns=("id",),
    )

    assert report["validation"]["is_valid"] is False
    assert report["validation"]["global_failure_count"] == 1
    assert report["validation"]["passed_record_count"] == 2
    assert report["validation"]["failed_record_count"] == 0
    assert report["quality"]["validity"] == 100
    header_rule = next(
        rule
        for rule in report["validation"]["executed_rules"]
        if rule["rule_code"] == "missing_required_column"
    )
    assert header_rule["issue_percentage_of_rows"] is None


def test_report_handles_dates_mixed_values_and_html_escaping(tmp_path) -> None:
    source = tmp_path / "input.csv"
    source.write_text(
        "date,mixed,note\n"
        "2024-01-01,10,<script>alert(1)</script>\n"
        "2024-01-03,unknown,safe\n",
        encoding="utf-8",
    )
    output = tmp_path / "report"

    report = generate_dataset_report(source, output)

    assert report["columns"][0]["inferred_type"] == "date"
    assert report["columns"][0]["date_span_days"] == 2
    assert report["columns"][1]["inferred_type"] == "mixed"
    assert report["columns"][1]["numeric_value_count"] == 1
    html = (output / "report.html").read_text(encoding="utf-8")
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html


def test_report_keeps_extreme_finite_statistics_strict_json_safe(tmp_path) -> None:
    source = tmp_path / "extreme.csv"
    source.write_text("value\n-1.7e308\n1.7e308\n", encoding="utf-8")
    output = tmp_path / "report"

    report = generate_dataset_report(source, output)
    column = report["columns"][0]
    serialized = (output / "report.json").read_text(encoding="utf-8")

    assert column["median"] == 0
    assert column["histogram"]
    assert all(
        math.isfinite(bound)
        for item in column["histogram"]
        for bound in (item["lower"], item["upper"])
    )
    assert json.loads(serialized)["columns"][0]["mean"] == 0


def test_integer_statistics_preserve_values_beyond_float_precision(tmp_path) -> None:
    source = tmp_path / "large-integers.csv"
    source.write_text("value\n9007199254740993\n9007199254740994\n", encoding="utf-8")

    report = generate_dataset_report(source, tmp_path / "report")

    assert report["columns"][0]["inferred_type"] == "integer"
    assert report["columns"][0]["minimum"] == 9007199254740993
    assert report["columns"][0]["maximum"] == 9007199254740994


def test_report_calculates_correlations_and_marks_constant_pairs_undefined(
    tmp_path,
) -> None:
    source = tmp_path / "correlations.csv"
    source.write_text(
        "x,y,constant\n1,2,5\n2,4,5\n3,6,5\n",
        encoding="utf-8",
    )
    output = tmp_path / "report"

    report = generate_dataset_report(source, output)

    correlations = {
        (item["left_column"], item["right_column"]): item
        for item in report["analysis"]["correlations"]
    }
    assert correlations[("x", "y")]["pearson_r"] == 1
    assert ("x", "constant") not in correlations
    assert report["columns"][2]["analysis_role"] == "constant"
    assert (output / "correlations.csv").is_file()


def test_report_creates_interpretable_vector_pdf_for_generic_columns(tmp_path) -> None:
    source = tmp_path / "input.csv"
    source.write_text(
        "measure,group\n1,East\n2,East\n3,West\n100,West\n",
        encoding="utf-8",
    )
    output = tmp_path / "report"

    report = generate_dataset_report(source, output)
    narrative = build_narrative(report)
    pdf = (output / "report.pdf").read_bytes()

    assert pdf.startswith(b"%PDF-")
    assert b"/Subtype /Image" not in pdf
    assert any("measure" in item and "ranges from" in item for item in narrative["observations"])
    assert any("group" in item and "category mix" in item for item in narrative["potential_uses"])


def test_report_pdf_escapes_markup_characters_in_source_metadata(tmp_path) -> None:
    source_directory = tmp_path / "sales&q1"
    source_directory.mkdir()
    source = source_directory / "sales.csv"
    output = tmp_path / "escaped-report"
    source.write_text("measure,group\n1,East\n2,West\n", encoding="utf-8")

    report = generate_dataset_report(source, output)
    report["execution"]["generated_at"] = "2026-01-01T10:20<&> \"review\""
    report["execution"]["execution_id"] = "<id&one>"
    pdf = (output / "report.pdf").read_bytes()
    direct_pdf = tmp_path / "direct.pdf"
    write_pdf_report(direct_pdf, report)

    assert pdf.startswith(b"%PDF-")
    assert "&" in report["execution"]["source_path"]
    assert direct_pdf.read_bytes().startswith(b"%PDF-")
    assert (output / "report.json").is_file()
    assert (output / "report.html").is_file()


def test_identifiers_and_constants_are_excluded_and_all_histogram_bins_are_shown(
    tmp_path,
) -> None:
    source = tmp_path / "input.csv"
    rows = "\n".join(f"{index},{index * 2},fixed" for index in range(1, 13))
    source.write_text(f"Id,measure,constant\n{rows}\n", encoding="utf-8")

    report = generate_dataset_report(source, tmp_path / "report")
    columns = {column["name"]: column for column in report["columns"]}
    chart = build_distribution_chart(columns["measure"])
    narrative = build_narrative(report)

    assert report["presentation"]["detailed_column_names"] == ["measure"]
    assert columns["Id"]["analysis_role"] == "identifier"
    assert columns["Id"]["statistics_status"] == "excluded"
    assert "mean" not in columns["Id"]
    assert columns["constant"]["analysis_role"] == "constant"
    assert columns["constant"]["statistics_status"] == "excluded"
    assert all(
        "Id" not in f"{item['left_column']} {item['right_column']}"
        for item in report["analysis"]["correlations"]
    )
    heatmap = build_correlation_heatmap(
        report["columns"],
        report["analysis"]["correlations"],
    )
    assert heatmap is None
    assert all("Id" not in item for item in narrative["observations"])
    assert chart is not None
    assert len(chart.values) == 10
    assert sum(count for _, count in chart.values) == 12
    assert (tmp_path / "report" / "charts" / "column-001.svg").exists()


def test_wide_report_limits_human_analysis_but_preserves_full_exports(
    tmp_path,
) -> None:
    source = tmp_path / "wide.csv"
    metric_names = [f"metric_{index:02}" for index in range(30)]
    headers = [
        *metric_names,
        "sparse_metric",
        "free_text",
        "record_id",
        "constant",
    ]
    rows = [
        [
            *(str((row_index + 1) * (column_index + 2)) for column_index in range(30)),
            str(row_index) if row_index < 5 else "",
            f"note_{row_index}",
            str(row_index + 1),
            "same",
        ]
        for row_index in range(20)
    ]
    source.write_text(
        ",".join(headers)
        + "\n"
        + "\n".join(",".join(row) for row in rows)
        + "\n",
        encoding="utf-8",
    )
    output = tmp_path / "wide-report"

    report = generate_dataset_report(source, output)

    displayed_names = report["presentation"]["detailed_column_names"]
    assert displayed_names == metric_names[:25]
    assert len(report["columns"]) == 34
    assert len(report["analysis"]["correlations"]) == 31 * 30 // 2
    assert len(json.loads((output / "report.json").read_text())["columns"]) == 34
    assert len((output / "columns.csv").read_text().splitlines()) == 35
    assert len((output / "correlations.csv").read_text().splitlines()) == 466
    assert len(list((output / "charts").glob("*.svg"))) == 25

    html = (output / "report.html").read_text(encoding="utf-8")
    column_section = html.split('<section id="columns">', 1)[1].split(
        "</section>",
        1,
    )[0]
    assert "<td>metric_00</td>" in column_section
    assert "<td>metric_29</td>" not in column_section
    assert "Showing 25 of 34 columns" in column_section
