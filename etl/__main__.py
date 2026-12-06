"""Command-line orchestration for the ETL batch."""

import argparse
from contextlib import contextmanager, suppress
from datetime import datetime
import json
from pathlib import Path
from secrets import token_hex

from mysql.connector import Error as MySQLError

from .config import connect_source
from .extract import extract
from .load import CommitUnknownError, connect_target, load
from .transform import build_stats, transform


_TRANSFORM_COUNTS = (
    "valid_students",
    "valid_payments",
    "rejected_students",
    "rejected_payments",
)
_LOAD_COUNTS = ("inserted", "updated", "unchanged")
_EXIT_CODES = {
    "SUCCESS": 0,
    "SUCCESS_WITH_REJECTS": 0,
    "FAILED": 1,
    "COMMIT_UNKNOWN": 3,
}


def _local_now():
    return datetime.now().astimezone()


def _make_run_dir(root, started_at):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    timestamp = started_at.strftime("%Y%m%d-%H%M%S")
    while True:
        candidate = root / f"{timestamp}-{token_hex(3)}"
        try:
            candidate.mkdir()
        except FileExistsError:
            continue
        return candidate


@contextmanager
def _connection(connect):
    connection = connect()
    try:
        yield connection
    finally:
        # Cleanup must preserve the stage error or the confirmed Load result.
        with suppress(Exception):
            connection.close()


def _safe_error(stage, error):
    # Driver and application exception text may include credentials.
    if isinstance(error, CommitUnknownError):
        detail = "Commit outcome unknown. Verify the target before retrying."
    elif isinstance(error, FileNotFoundError):
        detail = (
            "Input CSV file not found."
            if stage == "extract"
            else f"A required file was not found during {stage}."
        )
    elif isinstance(error, MySQLError) and type(error.errno) is int:
        detail = f"MySQL error {error.errno} during {stage}."
    else:
        detail = f"The {stage} stage could not be completed."
    return f"{type(error).__name__}: {detail}"


def run(students_path, runs_root="runs"):
    """Execute a batch, write its summary, and return the same record."""
    started_at = _local_now()
    run_dir = _make_run_dir(runs_root, started_at)
    summary = {
        "run_id": run_dir.name,
        "started_at": started_at.isoformat(timespec="seconds"),
        "finished_at": None,
        "status": "FAILED",
        "extracted_students": None,
        "extracted_payments": None,
        **dict.fromkeys(_TRANSFORM_COUNTS),
        **dict.fromkeys(_LOAD_COUNTS),
        "failed_stage": None,
        "error_message": None,
    }

    stage = "extract"
    try:
        if not Path(students_path).is_file():
            raise FileNotFoundError(students_path)
        with _connection(connect_source) as source:
            extracted = extract(students_path, source, run_dir)
        summary.update(
            extracted_students=len(extracted["students"]),
            extracted_payments=len(extracted["payments"]),
        )

        stage = "transform"
        transformed = transform(extracted, run_dir)
        stats = build_stats(extracted, transformed)
        summary.update({name: stats[name] for name in _TRANSFORM_COUNTS})
        success_status = (
            "SUCCESS_WITH_REJECTS" if stats["rejected_total"] else "SUCCESS"
        )

        stage = "load"
        with _connection(connect_target) as target:
            counts = load(transformed, target)
        summary.update({name: counts[name] for name in _LOAD_COUNTS})

        summary["status"] = success_status
    except Exception as error:
        if stage == "load" and isinstance(error, CommitUnknownError):
            summary["status"] = "COMMIT_UNKNOWN"
        summary["failed_stage"] = stage
        summary["error_message"] = _safe_error(stage, error)
    finally:
        summary["finished_at"] = _local_now().isoformat(timespec="seconds")
        (run_dir / "summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m etl")
    subcommands = parser.add_subparsers(dest="command", required=True)
    run_command = subcommands.add_parser("run", help="Run an ETL batch")
    run_command.add_argument("--students", required=True, type=Path)
    args = parser.parse_args(argv)

    try:
        summary = run(args.students)
    except OSError as error:
        parser.exit(1, f"{type(error).__name__}: Unable to create or write the run output.\n")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return _EXIT_CODES[summary["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
