from unittest.mock import MagicMock

import pytest

from etl.extract import extract, read_students


def test_header_only_csv_writes_empty_student_jsonl(tmp_path):
    students_path = tmp_path / "students.csv"
    students_path.write_text("ma_sv,ho_ten,lop\n", encoding="utf-8")

    connection = MagicMock()
    connection.cursor.return_value.__enter__.return_value.fetchall.return_value = []
    run_dir = tmp_path / "run"
    assert extract(students_path, connection, run_dir) == {
        "students": [],
        "payments": [],
    }
    assert (run_dir / "extract_students.jsonl").read_bytes() == b""


@pytest.mark.parametrize(
    "row",
    [
        "SV0001,Sinh viên Mẫu 01",
        "SV0001,Sinh viên Mẫu 01,D24HTTT01,extra",
    ],
)
def test_csv_rejects_rows_with_wrong_column_count(tmp_path, row):
    students_path = tmp_path / "students.csv"
    students_path.write_text(f"ma_sv,ho_ten,lop\n{row}\n", encoding="utf-8")

    with pytest.raises(ValueError, match=r"CSV dong 2 phai co dung 3 cot"):
        read_students(students_path)


def test_csv_preserves_quoted_values_and_physical_line_numbers(tmp_path):
    students_path = tmp_path / "students.csv"
    students_path.write_text(
        'ma_sv,ho_ten,lop\n'
        'SV0001,"Mẫu, Một\nDòng tiếp theo",D24HTTT01\n'
        'SV0002,Mẫu Hai,D24HTTT01\n',
        encoding="utf-8",
        newline="\n",
    )

    students = read_students(students_path)

    assert [row["source_row_id"] for row in students] == [2, 4]
    assert students[0]["ho_ten"] == "Mẫu, Một\nDòng tiếp theo"
