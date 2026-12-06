import json
from unittest.mock import MagicMock

import pytest

from etl.extract import extract


def test_extract_preserves_raw_data_and_writes_jsonl(tmp_path):
    csv_path = tmp_path / "students.csv"
    csv_path.write_text(
        "ma_sv,ho_ten,lop\n"
        " sv-0001 ,Sinh viên Mẫu 01,D24HTTT01\n",
        encoding="utf-8-sig",
    )

    raw_payment = {
        "source_row_id": 33,
        "payment_id": "P0031",
        "student_code": "SV0002",
        "paid_on_raw": "31/02/2026",
        "amount_raw": "500000",
    }
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchall.return_value = [raw_payment]

    run_dir = tmp_path / "run"
    result = extract(csv_path, connection, run_dir)

    assert result["students"] == [{
        "source_row_id": 2,
        "ma_sv": " sv-0001 ",
        "ho_ten": "Sinh viên Mẫu 01",
        "lop": "D24HTTT01",
    }]
    assert result["payments"] == [raw_payment]
    connection.cursor.assert_called_once_with(dictionary=True)
    assert "ORDER BY source_row_id" in cursor.execute.call_args.args[0]

    for source in ("students", "payments"):
        output = run_dir / f"extract_{source}.jsonl"
        rows = [json.loads(line) for line in output.read_text(
            encoding="utf-8"
        ).splitlines()]
        assert rows == result[source]


def test_missing_csv_stops_before_querying_mysql(tmp_path):
    connection = MagicMock()

    with pytest.raises(FileNotFoundError):
        extract(tmp_path / "missing.csv", connection, tmp_path / "run")

    connection.cursor.assert_not_called()


def test_invalid_header_stops_before_querying_mysql(tmp_path):
    csv_path = tmp_path / "students.csv"
    csv_path.write_text("id,name,class\n", encoding="utf-8")
    connection = MagicMock()

    with pytest.raises(ValueError, match="Header CSV"):
        extract(csv_path, connection, tmp_path / "run")

    connection.cursor.assert_not_called()


def test_mysql_read_failure_stops_before_writing_jsonl(tmp_path):
    csv_path = tmp_path / "students.csv"
    csv_path.write_text(
        "ma_sv,ho_ten,lop\nSV0001,Sinh viên Mẫu 01,D24HTTT01\n",
        encoding="utf-8",
    )
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.execute.side_effect = ConnectionError("MySQL unavailable")

    run_dir = tmp_path / "run"
    with pytest.raises(ConnectionError):
        extract(csv_path, connection, run_dir)

    assert not run_dir.exists()