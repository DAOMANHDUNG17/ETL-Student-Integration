import csv
import json
from pathlib import Path


STUDENT_FIELDS = ("ma_sv", "ho_ten", "lop")

PAYMENTS_QUERY = """
    SELECT source_row_id, payment_id, student_code, paid_on_raw, amount_raw
    FROM finance_src.payments
    ORDER BY source_row_id
"""


def read_students(students_path):
    students = []
    with Path(students_path).open(encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file, strict=True)
        if tuple(next(reader, ())) != STUDENT_FIELDS:
            raise ValueError("Header CSV phai la ma_sv,ho_ten,lop")

        while True:
            source_row_id = reader.line_num + 1
            row = next(reader, None)
            if row is None:
                break
            if len(row) != len(STUDENT_FIELDS):
                raise ValueError(f"CSV dong {source_row_id} phai co dung 3 cot")

            students.append({
                "source_row_id": source_row_id,
                **dict(zip(STUDENT_FIELDS, row, strict=True)),
            })
    return students


def write_jsonl(path, rows):
    with path.open("w", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")


def extract(students_path, source_conn, run_dir):
    students = read_students(students_path)
    with source_conn.cursor(dictionary=True) as cursor:
        cursor.execute(PAYMENTS_QUERY)
        payments = cursor.fetchall()

    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(run_dir / "extract_students.jsonl", students)
    write_jsonl(run_dir / "extract_payments.jsonl", payments)

    return {"students": students, "payments": payments}
