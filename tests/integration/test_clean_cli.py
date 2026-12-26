import csv
import json

from csv_analyzer.presentation.cli import main


def test_clean_command_writes_separate_csv_and_json_summary(capsys, tmp_path) -> None:
    source = tmp_path / "source.csv"
    output = tmp_path / "cleaned.csv"
    original_content = "id,name\n 1 , Ari \n1,Ari\n,\n"
    source.write_text(original_content, encoding="utf-8")

    exit_code = main(
        [
            "clean",
            str(source),
            "--output",
            str(output),
            "--trim-whitespace",
            "--drop-empty-rows",
            "--drop-duplicate-rows",
            "--json",
        ]
    )

    captured = capsys.readouterr()
    summary = json.loads(captured.out)
    with output.open(encoding="utf-8", newline="") as cleaned_file:
        rows = list(csv.reader(cleaned_file))
    assert exit_code == 0
    assert source.read_text(encoding="utf-8") == original_content
    assert rows == [["id", "name"], ["1", "Ari"]]
    assert summary["removed_empty_rows"] == 1
    assert summary["removed_duplicate_rows"] == 1


def test_clean_command_refuses_to_overwrite_existing_output(capsys, tmp_path) -> None:
    source = tmp_path / "source.csv"
    output = tmp_path / "output.csv"
    source.write_text("id\n1\n", encoding="utf-8")
    output.write_text("keep this\n", encoding="utf-8")

    exit_code = main(
        ["clean", str(source), "--output", str(output), "--drop-duplicate-rows"]
    )

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "File exists" in captured.err
    assert output.read_text(encoding="utf-8") == "keep this\n"


def test_clean_command_refuses_to_use_source_as_output(capsys, tmp_path) -> None:
    source = tmp_path / "source.csv"
    original_content = "id\n1\n"
    source.write_text(original_content, encoding="utf-8")

    exit_code = main(
        ["clean", str(source), "--output", str(source), "--drop-duplicate-rows"]
    )

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "different from the source" in captured.err
    assert source.read_text(encoding="utf-8") == original_content
