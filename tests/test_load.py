import copy
import datetime
from decimal import Decimal
from unittest.mock import Mock

from mysql.connector import errors as mysql_errors
import pytest

from etl import load as load_module
from etl.load import CommitUnknownError, connect_target, load


class FakeCursor:
    """Con trỏ giả lập hành vi MySQL cho unit test không cần CSDL thật."""

    def __init__(self, conn):
        self.conn = conn
        self._last_row = None
        self.closed = False

    def execute(self, sql, params=None):
        self.conn.executed.append((sql, params))
        normalized = " ".join(sql.strip().split())

        if self.conn.fail_on_payment_write and "payments" in normalized and (
            normalized.startswith("INSERT") or normalized.startswith("UPDATE")
        ):
            raise self.conn.fail_on_payment_write

        if normalized.startswith("SELECT full_name, class_code FROM students"):
            student_id = params[0]
            self._last_row = self.conn._tx_students.get(student_id)
        elif normalized.startswith("INSERT INTO students"):
            student_id, full_name, class_code = params
            self.conn._tx_students[student_id] = (full_name, class_code)
            self._last_row = None
        elif normalized.startswith("UPDATE students"):
            full_name, class_code, student_id = params
            self.conn._tx_students[student_id] = (full_name, class_code)
            self._last_row = None
        elif normalized.startswith("SELECT student_id, paid_on, amount_vnd FROM payments"):
            payment_id = params[0]
            self._last_row = self.conn._tx_payments.get(payment_id)
        elif normalized.startswith("INSERT INTO payments"):
            payment_id, student_id, paid_on, amount_vnd = params
            self.conn._tx_payments[payment_id] = (
                student_id,
                paid_on,
                Decimal(str(amount_vnd)),
            )
            self._last_row = None
        elif normalized.startswith("UPDATE payments"):
            student_id, paid_on, amount_vnd, payment_id = params
            self.conn._tx_payments[payment_id] = (
                student_id,
                paid_on,
                Decimal(str(amount_vnd)),
            )
            self._last_row = None
        else:
            raise AssertionError(f"Câu lệnh SQL không mong đợi: {sql}")

    def fetchone(self):
        return self._last_row

    def close(self):
        self.closed = True


class FakeConnection:
    """Kết nối giả lập có hỗ trợ transaction commit/rollback trong bộ nhớ."""

    def __init__(
        self,
        students=None,
        payments=None,
        fail_on_payment_write=None,
        commit_error=None,
    ):
        self.students = dict(students or {})
        self.payments = dict(payments or {})
        self._tx_students = dict(self.students)
        self._tx_payments = dict(self.payments)
        self.fail_on_payment_write = fail_on_payment_write
        self.commit_error = commit_error
        self.autocommit = False
        self.executed = []
        self.commit_calls = 0
        self.rollback_calls = 0
        self.last_cursor = None

    def cursor(self):
        self._tx_students = dict(self.students)
        self._tx_payments = dict(self.payments)
        self.last_cursor = FakeCursor(self)
        return self.last_cursor

    def commit(self):
        self.commit_calls += 1
        if self.commit_error is not None:
            raise self.commit_error
        self.students = dict(self._tx_students)
        self.payments = dict(self._tx_payments)

    def rollback(self):
        self.rollback_calls += 1
        self._tx_students = dict(self.students)
        self._tx_payments = dict(self.payments)


def sample_batch():
    return {
        "students": [
            {"student_id": "SV0001", "full_name": "Nguyễn Văn An", "class_code": "D24HTTT01"},
            {"student_id": "SV0021", "full_name": "Châu Bảo Trâm", "class_code": "D24HTTT02"},
        ],
        "payments": [
            {
                "payment_id": "P0001",
                "student_id": "SV0001",
                "paid_on": datetime.date(2026, 9, 1),
                "amount_vnd": 8500000,
            },
            {
                "payment_id": "P0002",
                "student_id": "SV0001",
                "paid_on": datetime.date(2026, 9, 15),
                "amount_vnd": 1200000,
            },
        ],
        "rejected": [
            {
                "source": "payments",
                "source_row_id": 35,
                "record_key": "P0035",
                "reason_code": "STUDENT_NOT_IN_BATCH",
                "reason_detail": "SV9999 không hợp lệ",
            }
        ],
    }


# ---------- 1. Đích rỗng -> tất cả inserted
def test_load_empty_target_inserts_all():
    conn = FakeConnection()
    batch = sample_batch()
    before = copy.deepcopy(batch)

    result = load(batch, conn)

    assert batch == before
    assert result["inserted"] == 4
    assert result["updated"] == 0
    assert result["unchanged"] == 0
    assert result["by_table"] == {
        "students": {"inserted": 2, "updated": 0, "unchanged": 0},
        "payments": {"inserted": 2, "updated": 0, "unchanged": 0},
    }
    assert conn.commit_calls == 1
    assert conn.rollback_calls == 0
    assert set(conn.students) == {"SV0001", "SV0021"}
    assert set(conn.payments) == {"P0001", "P0002"}
    assert conn.last_cursor.closed is True


# ---------- 2. Trùng dữ liệu hoàn toàn với Decimal từ MySQL -> unchanged
def test_load_identical_records_with_decimal_amount_are_unchanged():
    conn = FakeConnection(
        students={
            "SV0001": ("Nguyễn Văn An", "D24HTTT01"),
            "SV0021": ("Châu Bảo Trâm", "D24HTTT02"),
        },
        payments={
            "P0001": ("SV0001", datetime.date(2026, 9, 1), Decimal("8500000")),
            "P0002": ("SV0001", datetime.date(2026, 9, 15), Decimal("1200000")),
        },
    )

    result = load(sample_batch(), conn)

    assert (result["inserted"], result["updated"], result["unchanged"]) == (0, 0, 4)
    assert all(not sql.strip().upper().startswith(("INSERT", "UPDATE")) for sql, _ in conn.executed)
    assert conn.commit_calls == 1


# ---------- 3. Khác một trường nghiệp vụ -> updated đúng 1
def test_load_updates_only_changed_payment_record():
    conn = FakeConnection(
        students={
            "SV0001": ("Nguyễn Văn An", "D24HTTT01"),
            "SV0021": ("Châu Bảo Trâm", "D24HTTT02"),
        },
        payments={
            "P0001": ("SV0001", datetime.date(2026, 9, 1), Decimal("8500000")),
            "P0002": ("SV0001", datetime.date(2026, 9, 15), Decimal("1200000")),
        },
    )
    batch = sample_batch()
    batch["payments"][0]["amount_vnd"] = 8600000

    result = load(batch, conn)

    assert (result["inserted"], result["updated"], result["unchanged"]) == (0, 1, 3)
    assert result["by_table"]["payments"] == {"inserted": 0, "updated": 1, "unchanged": 1}
    assert conn.payments["P0001"][2] == Decimal("8600000")


def test_load_updates_only_changed_student_record():
    conn = FakeConnection(
        students={
            "SV0001": ("Nguyễn Văn An", "D24HTTT01"),
            "SV0021": ("Châu Bảo Trâm", "D24HTTT02"),
        },
        payments={
            "P0001": ("SV0001", datetime.date(2026, 9, 1), Decimal("8500000")),
            "P0002": ("SV0001", datetime.date(2026, 9, 15), Decimal("1200000")),
        },
    )
    batch = sample_batch()
    batch["students"][1]["class_code"] = "D24HTTT03"

    result = load(batch, conn)

    assert (result["inserted"], result["updated"], result["unchanged"]) == (0, 1, 3)
    assert result["by_table"]["students"] == {"inserted": 0, "updated": 1, "unchanged": 1}
    assert conn.students["SV0021"] == ("Châu Bảo Trâm", "D24HTTT03")


# ---------- 4. Thứ tự nạp: toàn bộ students trước payments
def test_load_processes_all_students_before_payments():
    conn = FakeConnection()
    load(sample_batch(), conn)

    tables = [
        "students" if " students " in f" {sql} " else "payments"
        for sql, _ in conn.executed
    ]
    last_student_idx = max(i for i, table in enumerate(tables) if table == "students")
    first_payment_idx = min(i for i, table in enumerate(tables) if table == "payments")

    assert last_student_idx < first_payment_idx


# ---------- 5. Lỗi khi ghi payments -> rollback, không commit, ném lại lỗi gốc
def test_load_rolls_back_and_reraises_on_payment_write_failure():
    fk_error = mysql_errors.IntegrityError(errno=1452, msg="Foreign key constraint fails")
    conn = FakeConnection(fail_on_payment_write=fk_error)

    with pytest.raises(mysql_errors.IntegrityError) as exc_info:
        load(sample_batch(), conn)

    assert exc_info.value is fk_error
    assert conn.rollback_calls == 1
    assert conn.commit_calls == 0
    assert conn.students == {}
    assert conn.payments == {}
    assert conn.last_cursor.closed is True


# ---------- 6. Lỗi kết nối lúc commit -> CommitUnknownError
@pytest.mark.parametrize(
    "commit_exc",
    [
        mysql_errors.OperationalError("Lost connection to MySQL server during commit"),
        mysql_errors.InterfaceError("MySQL Connection not available"),
    ],
)
def test_load_raises_commit_unknown_on_commit_connection_error(commit_exc):
    conn = FakeConnection(commit_error=commit_exc)

    with pytest.raises(CommitUnknownError, match="COMMIT_UNKNOWN") as exc_info:
        load(sample_batch(), conn)

    assert exc_info.value.__cause__ is commit_exc
    assert conn.commit_calls == 1
    assert conn.rollback_calls == 0


# ---------- 7. Không bao giờ chạy DELETE và giữ nguyên bản ghi vắng mặt
def test_load_never_executes_delete_and_preserves_absent_target_rows():
    conn = FakeConnection(
        students={"SV0099": ("Sinh Viên Cũ", "D23HTTT01")},
        payments={"P0099": ("SV0099", datetime.date(2025, 1, 10), Decimal("500000"))},
    )

    result = load(sample_batch(), conn)

    assert result["inserted"] == 4
    assert "SV0099" in conn.students
    assert "P0099" in conn.payments
    assert all("DELETE" not in sql.upper() for sql, _ in conn.executed)


# ---------- 8. Bỏ qua rejected và dùng SQL có tham số (%s)
def test_load_ignores_rejected_and_uses_parameterized_sql():
    conn = FakeConnection()
    load(sample_batch(), conn)

    assert "P0035" not in conn.payments
    assert "SV9999" not in conn.students
    for sql, params in conn.executed:
        assert "%s" in sql
        assert isinstance(params, tuple) and len(params) >= 1
        assert "Nguyễn Văn An" not in sql
        assert "8500000" not in sql


# ---------- 9. connect_target(): thiếu biến, sai port, cấu hình hợp lệ
@pytest.fixture
def target_settings(monkeypatch):
    values = {
        "TARGET_DB_HOST": "127.0.0.1",
        "TARGET_DB_PORT": "3306",
        "TARGET_DB_NAME": "etl_reporting",
        "TARGET_DB_USER": "etl_target_writer",
        "TARGET_DB_PASSWORD": "placeholder_password",
    }
    monkeypatch.setattr(load_module, "dotenv_values", lambda _: values)
    return values


@pytest.mark.parametrize(
    "missing_key",
    [
        "TARGET_DB_HOST",
        "TARGET_DB_PORT",
        "TARGET_DB_NAME",
        "TARGET_DB_USER",
        "TARGET_DB_PASSWORD",
    ],
)
def test_connect_target_missing_var_raises_without_connecting(
    target_settings, monkeypatch, missing_key
):
    del target_settings[missing_key]
    connect_mock = Mock()
    monkeypatch.setattr(load_module.mysql.connector, "connect", connect_mock)

    with pytest.raises(ValueError, match=missing_key):
        connect_target()

    connect_mock.assert_not_called()


def test_connect_target_invalid_port_raises_without_connecting(target_settings, monkeypatch):
    target_settings["TARGET_DB_PORT"] = "not-a-port"
    connect_mock = Mock()
    monkeypatch.setattr(load_module.mysql.connector, "connect", connect_mock)

    with pytest.raises(ValueError, match="TARGET_DB_PORT"):
        connect_target()

    connect_mock.assert_not_called()


def test_connect_target_uses_only_target_vars_and_expected_options(
    target_settings, monkeypatch
):
    fake_conn = Mock()
    connect_mock = Mock(return_value=fake_conn)
    monkeypatch.setattr(load_module.mysql.connector, "connect", connect_mock)

    connection = connect_target()

    assert connection is fake_conn
    connect_mock.assert_called_once_with(
        host="127.0.0.1",
        port=3306,
        database="etl_reporting",
        user="etl_target_writer",
        password="placeholder_password",
        connection_timeout=5,
        autocommit=False,
    )
