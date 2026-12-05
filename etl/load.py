"""Load: nạp dữ liệu sinh viên và thanh toán hợp lệ vào CSDL đích etl_reporting.

Giao diện theo docs/data_contract.md mục 6:
    connect_target() -> MySQLConnection (autocommit=False, connection_timeout=5)
    load(transformed, target_conn) -> {"inserted": int, "updated": int, "unchanged": int, "by_table": {...}}

Quy tắc chính:
- Chỉ dùng transformed["students"] và transformed["payments"]; bỏ qua rejected.
- Thêm mới nếu khóa chính chưa có, cập nhật nếu dữ liệu nghiệp vụ thay đổi,
  giữ nguyên nếu giống hệt (so sánh cùng kiểu). Tuyệt đối không xóa bản ghi đích.
- Nạp toàn bộ students trước rồi payments trong một transaction duy nhất.
- Lỗi trước commit -> rollback và ném lại lỗi gốc.
- Lỗi kết nối trong lúc commit -> ném CommitUnknownError (chứa "COMMIT_UNKNOWN").
"""

from contextlib import suppress
import datetime
from pathlib import Path

from dotenv import dotenv_values
import mysql.connector
from mysql.connector import errors as mysql_errors

TARGET_ENV_VARS = (
    "TARGET_DB_HOST",
    "TARGET_DB_PORT",
    "TARGET_DB_NAME",
    "TARGET_DB_USER",
    "TARGET_DB_PASSWORD",
)

_COMMIT_UNKNOWN_ERRORS = (
    mysql_errors.OperationalError,
    mysql_errors.InterfaceError,
    ConnectionError,
    TimeoutError,
    OSError,
)

_SELECT_STUDENT_SQL = (
    "SELECT full_name, class_code FROM students WHERE student_id = %s"
)
_INSERT_STUDENT_SQL = (
    "INSERT INTO students (student_id, full_name, class_code) VALUES (%s, %s, %s)"
)
_UPDATE_STUDENT_SQL = (
    "UPDATE students SET full_name = %s, class_code = %s WHERE student_id = %s"
)

_SELECT_PAYMENT_SQL = (
    "SELECT student_id, paid_on, amount_vnd FROM payments WHERE payment_id = %s"
)
_INSERT_PAYMENT_SQL = (
    "INSERT INTO payments (payment_id, student_id, paid_on, amount_vnd) "
    "VALUES (%s, %s, %s, %s)"
)
_UPDATE_PAYMENT_SQL = (
    "UPDATE payments SET student_id = %s, paid_on = %s, amount_vnd = %s "
    "WHERE payment_id = %s"
)


class CommitUnknownError(RuntimeError):
    """Lỗi xảy ra trong lúc commit khiến kết quả giao dịch chưa xác định (COMMIT_UNKNOWN)."""


def connect_target(env_path=None):
    """Mở kết nối ghi riêng tới CSDL đích bằng 5 biến TARGET_DB_* trong .env."""
    resolved_env = (
        Path(env_path)
        if env_path is not None
        else Path(__file__).resolve().parents[1] / ".env"
    )
    settings = dotenv_values(resolved_env) or {}

    missing = [
        key
        for key in TARGET_ENV_VARS
        if not str(settings.get(key) or "").strip()
    ]
    if missing:
        raise ValueError(
            "Thiếu biến cấu hình CSDL đích trong .env: " + ", ".join(missing)
        )

    raw_port = str(settings["TARGET_DB_PORT"]).strip()
    try:
        port = int(raw_port)
    except ValueError as exc:
        raise ValueError(
            f"TARGET_DB_PORT không phải số nguyên hợp lệ: {raw_port!r}"
        ) from exc

    return mysql.connector.connect(
        host=str(settings["TARGET_DB_HOST"]).strip(),
        port=port,
        database=str(settings["TARGET_DB_NAME"]).strip(),
        user=str(settings["TARGET_DB_USER"]).strip(),
        password=str(settings["TARGET_DB_PASSWORD"]),
        connection_timeout=5,
        autocommit=False,
    )


def _normalize_date(value):
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    if isinstance(value, str):
        return datetime.date.fromisoformat(value)
    return value


def _normalize_amount(value):
    return int(value)


def _load_students(cursor, students):
    counts = {"inserted": 0, "updated": 0, "unchanged": 0}
    for student in students:
        student_id = student["student_id"]
        full_name = student["full_name"]
        class_code = student["class_code"]

        cursor.execute(_SELECT_STUDENT_SQL, (student_id,))
        existing = cursor.fetchone()
        if existing is None:
            cursor.execute(_INSERT_STUDENT_SQL, (student_id, full_name, class_code))
            counts["inserted"] += 1
            continue

        db_full_name, db_class_code = existing
        if (db_full_name, db_class_code) == (full_name, class_code):
            counts["unchanged"] += 1
        else:
            cursor.execute(_UPDATE_STUDENT_SQL, (full_name, class_code, student_id))
            counts["updated"] += 1
    return counts


def _load_payments(cursor, payments):
    counts = {"inserted": 0, "updated": 0, "unchanged": 0}
    for payment in payments:
        payment_id = payment["payment_id"]
        student_id = payment["student_id"]
        paid_on = _normalize_date(payment["paid_on"])
        amount_vnd = _normalize_amount(payment["amount_vnd"])

        cursor.execute(_SELECT_PAYMENT_SQL, (payment_id,))
        existing = cursor.fetchone()
        if existing is None:
            cursor.execute(
                _INSERT_PAYMENT_SQL,
                (payment_id, student_id, paid_on, amount_vnd),
            )
            counts["inserted"] += 1
            continue

        db_student_id, db_paid_on, db_amount = existing
        same_record = (
            db_student_id == student_id
            and _normalize_date(db_paid_on) == paid_on
            and _normalize_amount(db_amount) == amount_vnd
        )
        if same_record:
            counts["unchanged"] += 1
        else:
            cursor.execute(
                _UPDATE_PAYMENT_SQL,
                (student_id, paid_on, amount_vnd, payment_id),
            )
            counts["updated"] += 1
    return counts


def load(transformed, target_conn):
    """Nạp students trước rồi payments trong một transaction; trả về thống kê sau commit."""
    students = transformed["students"]
    payments = transformed["payments"]

    if getattr(target_conn, "autocommit", False) is True:
        target_conn.autocommit = False

    cursor = target_conn.cursor()
    try:
        student_counts = _load_students(cursor, students)
        payment_counts = _load_payments(cursor, payments)
    except Exception:
        with suppress(Exception):
            target_conn.rollback()
        raise
    finally:
        if hasattr(cursor, "close"):
            cursor.close()

    try:
        target_conn.commit()
    except _COMMIT_UNKNOWN_ERRORS as exc:
        raise CommitUnknownError(
            "COMMIT_UNKNOWN: Mất kết nối hoặc lỗi trong lúc commit giao dịch Load "
            f"({exc}). Hãy kiểm tra trạng thái CSDL đích trước khi chạy lại."
        ) from exc

    return {
        "inserted": student_counts["inserted"] + payment_counts["inserted"],
        "updated": student_counts["updated"] + payment_counts["updated"],
        "unchanged": student_counts["unchanged"] + payment_counts["unchanged"],
        "by_table": {
            "students": student_counts,
            "payments": payment_counts,
        },
    }
