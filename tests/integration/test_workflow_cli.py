import json

from csv_analyzer.presentation.cli import main


def _write_workflow(path, input_path, steps) -> None:
    path.write_text(
        json.dumps(
            {
                "name": "Test workflow",
                "input": str(input_path),
                "steps": steps,
            }
        ),
        encoding="utf-8",
    )


def test_run_command_executes_steps_and_saves_report(capsys, tmp_path) -> None:
    source = tmp_path / "input.csv"
    source.write_text("id,name\n1,Ari\n2,Bea\n", encoding="utf-8")
    workflow_path = tmp_path / "workflow.json"
    report_path = tmp_path / "report.json"
    _write_workflow(
        workflow_path,
        source,
        [
            {"type": "validate", "required_columns": ["id"], "unique_columns": ["id"]},
            {"type": "analyze"},
        ],
    )

    exit_code = main(["run", str(workflow_path), "--report", str(report_path)])

    output = capsys.readouterr().out
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert exit_code == 0
    assert "Test workflow' success" in output
    assert report["status"] == "success"
    assert [step["operation"] for step in report["steps"]] == ["validate", "analyze"]
    assert all(step["status"] == "success" for step in report["steps"])


def test_run_command_persists_failed_validation_and_stops(capsys, tmp_path) -> None:
    source = tmp_path / "input.csv"
    source.write_text("id\n1\n1\n", encoding="utf-8")
    workflow_path = tmp_path / "workflow.json"
    report_path = tmp_path / "report.json"
    _write_workflow(
        workflow_path,
        source,
        [
            {"type": "validate", "unique_columns": ["id"]},
            {"type": "analyze"},
        ],
    )

    exit_code = main(["run", str(workflow_path), "--report", str(report_path)])

    output = capsys.readouterr().out
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert exit_code == 1
    assert "failed" in output
    assert report["status"] == "failed"
    assert len(report["steps"]) == 1
    assert report["steps"][0]["status"] == "failed"
    issue_codes = {
        issue["code"] for issue in report["steps"][0]["result"]["issues"]
    }
    assert "duplicate_values" in issue_codes


def test_run_command_does_not_modify_source_when_later_step_fails(
    capsys,
    tmp_path,
) -> None:
    source = tmp_path / "input.csv"
    output = tmp_path / "cleaned.csv"
    original_content = "id,name\n 1 , Ari \n1,Ari\n"
    source.write_text(original_content, encoding="utf-8")
    workflow_path = tmp_path / "workflow.json"
    report_path = tmp_path / "report.json"
    _write_workflow(
        workflow_path,
        source,
        [
            {
                "type": "clean",
                "output": str(output),
                "trim_whitespace": True,
                "drop_duplicate_rows": True,
            },
            {"type": "validate", "required_columns": ["missing"]},
            {"type": "analyze"},
        ],
    )

    exit_code = main(["run", str(workflow_path), "--report", str(report_path)])

    capsys.readouterr()
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert exit_code == 1
    assert source.read_text(encoding="utf-8") == original_content
    assert output.exists()
    assert [step["status"] for step in report["steps"]] == ["success", "failed"]
    assert len(report["steps"]) == 2


def test_run_command_refuses_existing_report_before_running_workflow(
    capsys,
    tmp_path,
) -> None:
    source = tmp_path / "input.csv"
    source.write_text("id\n1\n", encoding="utf-8")
    workflow_path = tmp_path / "workflow.json"
    report_path = tmp_path / "report.json"
    report_path.write_text("preserve", encoding="utf-8")
    _write_workflow(workflow_path, source, [{"type": "analyze"}])

    exit_code = main(["run", str(workflow_path), "--report", str(report_path)])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "already exists" in captured.err
    assert report_path.read_text(encoding="utf-8") == "preserve"


def test_run_command_passes_cleaned_output_to_following_steps(capsys, tmp_path) -> None:
    source = tmp_path / "input.csv"
    output = tmp_path / "cleaned.csv"
    source.write_text("id,name\n 1 , Ari \n1,Ari\n", encoding="utf-8")
    workflow_path = tmp_path / "workflow.json"
    report_path = tmp_path / "report.json"
    _write_workflow(
        workflow_path,
        source,
        [
            {
                "type": "clean",
                "output": str(output),
                "trim_whitespace": True,
                "drop_duplicate_rows": True,
            },
            {"type": "validate", "required_columns": ["id"], "unique_columns": ["id"]},
            {"type": "analyze"},
        ],
    )

    exit_code = main(["run", str(workflow_path), "--report", str(report_path)])

    capsys.readouterr()
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert exit_code == 0
    assert report["status"] == "success"
    assert report["steps"][0]["output_path"] == str(output)
    assert report["steps"][1]["input_path"] == str(output)
    assert report["steps"][2]["input_path"] == str(output)


def test_run_command_records_input_errors_as_failed_steps(capsys, tmp_path) -> None:
    missing_source = tmp_path / "missing.csv"
    workflow_path = tmp_path / "workflow.json"
    report_path = tmp_path / "report.json"
    _write_workflow(workflow_path, missing_source, [{"type": "analyze"}])

    exit_code = main(["run", str(workflow_path), "--report", str(report_path)])

    output = capsys.readouterr().out
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert exit_code == 1
    assert "failed" in output
    assert report["status"] == "failed"
    assert report["steps"][0]["status"] == "failed"
    assert report["steps"][0]["result"] is None
    assert "Could not read CSV" in report["steps"][0]["error"]
