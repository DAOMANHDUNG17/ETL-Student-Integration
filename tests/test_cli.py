import json
from datetime import datetime
from unittest.mock import Mock

import pytest

from etl import __main__ as cli


SUMMARY_FIELDS = {
    "run_id", "started_at", "finished_at", "status",
    "extracted_students", "extracted_payments",
    "valid_students", "valid_payments", "rejected_students", "rejected_payments",
    "inserted", "updated", "unchanged", "failed_stage", "error_message",
}


@pytest.fixture
def pipeline(monkeypatch, tmp_path_factory):
    students_csv = tmp_path_factory.mktemp("cli-input") / "students.csv"
    students_csv.write_text("ma_sv,ho_ten,lop\n", encoding="utf-8")
    source = Mock()
    target = Mock()
    extracted = {"students": [object(), object()], "payments": [object()]}
    transformed = {
        "students": [object()],
        "payments": [object()],
        "rejected": [{"source": "students", "reason_code": "INVALID_STUDENT_ID"}],
    }
    pipeline = Mock()
    pipeline.connect_source.return_value = source
    pipeline.connect_target.return_value = target
    pipeline.extract.return_value = extracted
    pipeline.transform.return_value = transformed
    pipeline.load.return_value = {"inserted": 2, "updated": 0, "unchanged": 0}
    pipeline.attach_mock(source.close, "close_source")
    pipeline.attach_mock(target.close, "close_target")
    for name in ("connect_source", "connect_target", "extract", "transform", "load"):
        monkeypatch.setattr(cli, name, getattr(pipeline, name))
    pipeline.students_csv = students_csv
    return pipeline


def read_summary(tmp_path, summary):
    path = tmp_path / summary["run_id"] / "summary.json"
    assert json.loads(path.read_text(encoding="utf-8")) == summary


def test_success_with_rejects_writes_complete_summary(pipeline, tmp_path):
    students_path = pipeline.students_csv
    summary = cli.run(students_path, tmp_path)

    assert set(summary) == SUMMARY_FIELDS
    assert summary["status"] == "SUCCESS_WITH_REJECTS"
    assert (summary["extracted_students"], summary["extracted_payments"]) == (2, 1)
    assert (summary["valid_students"], summary["valid_payments"]) == (1, 1)
    assert (summary["rejected_students"], summary["rejected_payments"]) == (1, 0)
    assert (summary["inserted"], summary["updated"], summary["unchanged"]) == (2, 0, 0)
    assert summary["failed_stage"] is summary["error_message"] is None
    assert datetime.fromisoformat(summary["started_at"]).utcoffset() is not None
    assert datetime.fromisoformat(summary["finished_at"]).utcoffset() is not None
    run_dir = tmp_path / summary["run_id"]
    pipeline.extract.assert_called_once_with(
        students_path, pipeline.connect_source.return_value, run_dir
    )
    pipeline.transform.assert_called_once_with(pipeline.extract.return_value, run_dir)
    pipeline.load.assert_called_once_with(
        pipeline.transform.return_value, pipeline.connect_target.return_value
    )
    assert [call[0] for call in pipeline.mock_calls] == [
        "connect_source", "extract", "close_source", "transform",
        "connect_target", "load", "close_target",
    ]
    read_summary(tmp_path, summary)


def test_success_without_rejects(pipeline, tmp_path):
    pipeline.transform.return_value = {
        **pipeline.extract.return_value,
        "rejected": [],
    }
    pipeline.load.return_value = {"inserted": 3, "updated": 0, "unchanged": 0}

    summary = cli.run(pipeline.students_csv, tmp_path)

    assert summary["status"] == "SUCCESS"
    assert (summary["rejected_students"], summary["rejected_payments"]) == (0, 0)
    assert summary["inserted"] == 3
    read_summary(tmp_path, summary)


def test_missing_csv_stops_before_opening_source_or_target(pipeline, tmp_path):
    pipeline.connect_source.side_effect = ConnectionError("MySQL unavailable")

    summary = cli.run(tmp_path / "missing.csv", tmp_path)

    assert summary["status"] == "FAILED"
    assert summary["failed_stage"] == "extract"
    assert summary["error_message"] == "FileNotFoundError: Input CSV file not found."
    for key in SUMMARY_FIELDS - {
        "run_id", "started_at", "finished_at", "status", "failed_stage", "error_message",
    }:
        assert summary[key] is None
    pipeline.connect_source.assert_not_called()
    pipeline.close_source.assert_not_called()
    pipeline.extract.assert_not_called()
    pipeline.transform.assert_not_called()
    pipeline.connect_target.assert_not_called()
    read_summary(tmp_path, summary)


def test_transform_failure_keeps_extract_counts_and_skips_target(pipeline, tmp_path):
    pipeline.transform.side_effect = ValueError("invalid transform input")

    summary = cli.run(pipeline.students_csv, tmp_path)

    assert (summary["status"], summary["failed_stage"]) == ("FAILED", "transform")
    assert (summary["extracted_students"], summary["extracted_payments"]) == (2, 1)
    assert summary["valid_students"] is summary["inserted"] is None
    pipeline.close_source.assert_called_once_with()
    pipeline.connect_target.assert_not_called()
    read_summary(tmp_path, summary)


def test_load_failure_closes_both_connections_and_hides_secrets(pipeline, tmp_path):
    pipeline.load.side_effect = RuntimeError("boot failure password=test-secret")

    summary = cli.run(pipeline.students_csv, tmp_path)

    assert (summary["status"], summary["failed_stage"]) == ("FAILED", "load")
    assert summary["error_message"].startswith("RuntimeError:")
    assert "test-secret" not in summary["error_message"]
    assert summary["valid_students"] == summary["valid_payments"] == 1
    assert summary["inserted"] is summary["updated"] is summary["unchanged"] is None
    pipeline.close_source.assert_called_once_with()
    pipeline.close_target.assert_called_once_with()
    read_summary(tmp_path, summary)


def test_unknown_commit_uses_exit_three_even_if_close_fails(
    pipeline, monkeypatch, tmp_path, capsys
):
    pipeline.load.side_effect = cli.CommitUnknownError("unknown commit")
    pipeline.close_target.side_effect = RuntimeError("close failed")
    monkeypatch.chdir(tmp_path)

    assert cli.main(["run", "--students", str(pipeline.students_csv)]) == 3

    summary = json.loads(capsys.readouterr().out)
    assert (summary["status"], summary["failed_stage"]) == ("COMMIT_UNKNOWN", "load")
    assert summary["inserted"] is summary["updated"] is summary["unchanged"] is None
    pipeline.close_source.assert_called_once_with()
    pipeline.close_target.assert_called_once_with()
    read_summary(tmp_path / "runs", summary)


def test_repeated_runs_create_separate_summaries(pipeline, tmp_path):
    first = cli.run(pipeline.students_csv, tmp_path)
    second = cli.run(pipeline.students_csv, tmp_path)

    assert first["run_id"] != second["run_id"]
    assert {p.name for p in tmp_path.iterdir()} == {first["run_id"], second["run_id"]}
    read_summary(tmp_path, first)
    read_summary(tmp_path, second)


def test_run_id_collision_preserves_existing_output(pipeline, monkeypatch, tmp_path):
    moment = datetime.fromisoformat("2026-12-05T16:05:01+07:00")
    existing = tmp_path / "20261205-160501-aabbcc"
    existing.mkdir()
    marker = existing / "summary.json"
    marker.write_text("existing", encoding="utf-8")
    suffixes = iter(("aabbcc", "ddeeff"))
    monkeypatch.setattr(cli, "_local_now", lambda: moment)
    monkeypatch.setattr(cli, "token_hex", lambda _: next(suffixes))

    summary = cli.run(pipeline.students_csv, tmp_path)

    assert marker.read_text(encoding="utf-8") == "existing"
    assert summary["run_id"] == "20261205-160501-ddeeff"
    read_summary(tmp_path, summary)


@pytest.mark.parametrize(("load_fails", "exit_code"), [(False, 0), (True, 1)])
def test_cli_prints_summary_and_returns_exit_code(
    pipeline, monkeypatch, tmp_path, capsys, load_fails, exit_code
):
    if load_fails:
        pipeline.load.side_effect = RuntimeError("load failed")
    monkeypatch.chdir(tmp_path)

    assert cli.main(["run", "--students", str(pipeline.students_csv)]) == exit_code

    summary = json.loads(capsys.readouterr().out)
    read_summary(tmp_path / "runs", summary)


def test_cli_requires_students_argument(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as error:
        cli.main(["run"])
    assert error.value.code == 2
    assert not (tmp_path / "runs").exists()
