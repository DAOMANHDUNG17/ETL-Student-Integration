import copy
import csv
import datetime
import json
from pathlib import Path

import pytest

from etl import transform as t
from etl.transform import RowError, load_extracted, transform

FIXTURES = Path(__file__).parent / "fixtures" / "transform"


def student(row_id, ma_sv="SV0001", ho_ten="Nguyễn Văn An", lop="D24HTTT01"):
    return {"source_row_id": row_id, "ma_sv": ma_sv, "ho_ten": ho_ten, "lop": lop}


def payment(row_id, pid="P0001", sv="SV0001", day="2026-09-01", amount="8500000"):
    return {"source_row_id": row_id, "payment_id": pid, "student_code": sv,
            "paid_on_raw": day, "amount_raw": amount}


def reasons(result):
    return [(r["source"], r["source_row_id"], r["reason_code"]) for r in result["rejected"]]


# ---------- T03: mã sinh viên
@pytest.mark.parametrize("raw", [" sv-0001 ", "SV0001", "sv0001", "Sv0001", "SV 0001", "SV-0001"])
def test_student_id_accepted(raw):
    assert t.normalize_student_id(raw) == "SV0001"


@pytest.mark.parametrize("raw", ["SV01", "SV1", "SV00001", "0001", "SV--0001", "SV  0001",
                                 "SVA001", "S0001", "SV0001X"])
def test_student_id_rejected(raw):
    with pytest.raises(RowError) as error:
        t.normalize_student_id(raw)
    assert error.value.code == t.INVALID_STUDENT_ID


def test_student_id_keeps_leading_zero():
    assert t.normalize_student_id("sv-0010") == "SV0010"


# ---------- T04: mã thanh toán, họ tên, lớp
@pytest.mark.parametrize("raw", ["P0001", "p0001", " p-0001 ", "P 0001"])
def test_payment_id_accepted(raw):
    assert t.normalize_payment_id(raw) == "P0001"


@pytest.mark.parametrize("raw", ["P1", "P00001", "PA0001", "0001"])
def test_payment_id_rejected(raw):
    with pytest.raises(RowError) as error:
        t.normalize_payment_id(raw)
    assert error.value.code == t.INVALID_PAYMENT_ID


def test_full_name_trim_collapse_and_nfc():
    decomposed = "Nguyễn  Văn   An"  # tiếng Việt dạng tổ hợp (NFD)
    assert t.normalize_full_name(f"  {decomposed} ") == "Nguyễn Văn An"


def test_full_name_length_limit():
    assert len(t.normalize_full_name("A" * 120)) == 120
    with pytest.raises(RowError) as error:
        t.normalize_full_name("A" * 121)
    assert error.value.code == t.INVALID_FULL_NAME


def test_class_code_upper_and_limit():
    assert t.normalize_class_code(" d24httt01 ") == "D24HTTT01"
    with pytest.raises(RowError) as error:
        t.normalize_class_code("X" * 21)
    assert error.value.code == t.INVALID_CLASS_CODE


# ---------- T05: ngày
@pytest.mark.parametrize("raw,expected", [
    ("2026-09-01", datetime.date(2026, 9, 1)),
    ("01/09/2026", datetime.date(2026, 9, 1)),
    (" 29/02/2024 ", datetime.date(2024, 2, 29)),
    ("1000-01-01", datetime.date(1000, 1, 1)),
    ("31/12/9999", datetime.date(9999, 12, 31)),
])
def test_date_accepted(raw, expected):
    assert t.parse_date(raw) == expected


@pytest.mark.parametrize("raw", ["31/02/2026", "29/02/2026", "2026-13-01", "1/9/2026",
                                 "2026-9-1", "2026/09/01", "09-01-2026", "abc"])
def test_date_invalid(raw):
    with pytest.raises(RowError) as error:
        t.parse_date(raw)
    assert error.value.code == t.INVALID_DATE


@pytest.mark.parametrize("raw", ["0999-01-01", "01/01/0000"])
def test_date_year_out_of_range(raw):
    with pytest.raises(RowError) as error:
        t.parse_date(raw)
    assert error.value.code == t.DATE_OUT_OF_RANGE


# ---------- T06: số tiền
@pytest.mark.parametrize("raw,expected", [("1", 1), ("8500000", 8500000), (" 4500000 ", 4500000),
                                          ("999999999999", 999999999999)])
def test_amount_accepted(raw, expected):
    assert t.parse_amount(raw) == expected


@pytest.mark.parametrize("raw", ["4.500.000", "4,500,000", "4500000đ", "100.5", "1e6", "abc"])
def test_amount_invalid_format(raw):
    with pytest.raises(RowError) as error:
        t.parse_amount(raw)
    assert error.value.code == t.INVALID_AMOUNT


@pytest.mark.parametrize("raw", ["0", "-4500000", "1000000000000"])
def test_amount_out_of_range(raw):
    with pytest.raises(RowError) as error:
        t.parse_amount(raw)
    assert error.value.code == t.AMOUNT_OUT_OF_RANGE


# ---------- T07: trường bắt buộc
@pytest.mark.parametrize("field", ["ma_sv", "ho_ten", "lop"])
@pytest.mark.parametrize("empty", ["", "   ", None])
def test_student_missing_required(tmp_path, field, empty):
    row = student(2)
    row[field] = empty
    result = transform({"students": [row], "payments": []}, tmp_path)
    assert reasons(result) == [("students", 2, t.MISSING_REQUIRED)]


def test_payment_missing_required(tmp_path):
    result = transform({"students": [student(2)], "payments": [payment(1, amount=None)]}, tmp_path)
    assert reasons(result) == [("payments", 1, t.MISSING_REQUIRED)]


# ---------- T08: một lý do chính theo thứ tự cột
def test_primary_reason_follows_column_order(tmp_path):
    rows = [student(2, ma_sv="SV01", ho_ten="", lop="")]
    pays = [payment(1, pid="P1", day="31/02/2026", amount="-1"),
            payment(2, day="31/02/2026", amount="-1")]
    result = transform({"students": rows, "payments": pays}, tmp_path)
    assert reasons(result) == [
        ("students", 2, t.INVALID_STUDENT_ID),
        ("payments", 1, t.INVALID_PAYMENT_ID),
        ("payments", 2, t.INVALID_DATE),
    ]


def test_invalid_rows_do_not_join_duplicate_groups(tmp_path):
    rows = [student(2), student(3, lop="")]
    result = transform({"students": rows, "payments": []}, tmp_path)
    assert reasons(result) == [("students", 3, t.MISSING_REQUIRED)]
    assert len(result["students"]) == 1


# ---------- T09, T10: trùng
def test_identical_duplicate_keeps_smallest_row(tmp_path):
    rows = [student(23, ma_sv="SV0001"), student(2, ma_sv=" sv-0001 ")]
    result = transform({"students": rows, "payments": []}, tmp_path)
    assert result["students"] == [{"student_id": "SV0001", "full_name": "Nguyễn Văn An",
                                   "class_code": "D24HTTT01"}]
    assert reasons(result) == [("students", 23, t.DUPLICATE_IDENTICAL)]


def test_duplicate_compares_normalized_values(tmp_path):
    rows = [student(2, ho_ten="Nguyễn  Văn An", lop="d24httt01"), student(3)]
    result = transform({"students": rows, "payments": []}, tmp_path)
    assert reasons(result) == [("students", 3, t.DUPLICATE_IDENTICAL)]


def test_conflict_rejects_whole_group(tmp_path):
    rows = [student(24, "SV0100", lop="D24HTTT01"), student(25, "SV0100", lop="D24HTTT02"),
            student(30, "SV0100", lop="D24HTTT01")]
    result = transform({"students": rows, "payments": []}, tmp_path)
    assert result["students"] == []
    assert [r[2] for r in reasons(result)] == [t.DUPLICATE_CONFLICT] * 3
    assert "24, 25, 30" in result["rejected"][0]["reason_detail"]


def test_payment_conflict(tmp_path):
    pays = [payment(1, amount="100"), payment(2, amount="200")]
    result = transform({"students": [student(2)], "payments": pays}, tmp_path)
    assert result["payments"] == []
    assert [r[2] for r in reasons(result)] == [t.DUPLICATE_CONFLICT] * 2


# ---------- T11: tham chiếu sinh viên trong lô
def test_payment_needs_valid_student_in_batch(tmp_path):
    rows = [student(2), student(24, "SV0100", lop="A"), student(25, "SV0100", lop="B")]
    pays = [payment(1), payment(2, pid="P0002", sv="SV9999"), payment(3, pid="P0003", sv="SV0100")]
    result = transform({"students": rows, "payments": pays}, tmp_path)
    assert [p["payment_id"] for p in result["payments"]] == ["P0001"]
    assert ("payments", 2, t.STUDENT_NOT_IN_BATCH) in reasons(result)
    assert ("payments", 3, t.STUDENT_NOT_IN_BATCH) in reasons(result)


def test_payment_student_code_is_normalized(tmp_path):
    result = transform({"students": [student(2)], "payments": [payment(1, sv=" sv-0001 ")]}, tmp_path)
    assert result["payments"][0]["student_id"] == "SV0001"


# ---------- T12, T13: kiểu dữ liệu, file ra, không sửa đầu vào
def test_output_types_and_input_not_modified(tmp_path):
    extracted = {"students": [student(2, ma_sv=" sv-0001 ")], "payments": [payment(1, day="01/09/2026")]}
    before = copy.deepcopy(extracted)
    result = transform(extracted, tmp_path)
    assert extracted == before
    pay = result["payments"][0]
    assert isinstance(pay["paid_on"], datetime.date) and isinstance(pay["amount_vnd"], int)
    assert set(result) == {"students", "payments", "rejected"}


def test_empty_input_writes_header_only(tmp_path):
    transform({"students": [], "payments": []}, tmp_path)
    assert (tmp_path / "valid_students.csv").read_text(encoding="utf-8") == \
        "student_id,full_name,class_code\n"
    assert (tmp_path / "rejected.csv").read_text(encoding="utf-8") == \
        "source,source_row_id,record_key,reason_code,reason_detail\n"


def test_record_key_uses_trimmed_raw_value_when_unreadable(tmp_path):
    result = transform({"students": [student(26, ma_sv=" SV01 ")], "payments": []}, tmp_path)
    assert result["rejected"][0]["record_key"] == "SV01"


# ---------- TC02: bộ dữ liệu giả lập 25 + 35 (fixture sinh từ students.csv + seed_source.sql)
def test_sample_dataset_21_30_9(tmp_path):
    extracted = load_extracted(FIXTURES)
    result = transform(extracted, tmp_path)
    assert len(result["students"]) == 21
    assert len(result["payments"]) == 30
    assert reasons(result) == [
        ("students", 23, t.DUPLICATE_IDENTICAL),
        ("students", 24, t.DUPLICATE_CONFLICT),
        ("students", 25, t.DUPLICATE_CONFLICT),
        ("students", 26, t.INVALID_STUDENT_ID),
        ("payments", 31, t.DUPLICATE_IDENTICAL),
        ("payments", 32, t.DUPLICATE_IDENTICAL),
        ("payments", 33, t.INVALID_DATE),
        ("payments", 34, t.AMOUNT_OUT_OF_RANGE),
        ("payments", 35, t.STUDENT_NOT_IN_BATCH),
    ]
    with (tmp_path / "valid_payments.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    assert rows[0] == {"payment_id": "P0001", "student_id": "SV0001",
                       "paid_on": "2026-09-01", "amount_vnd": "8500000"}
    stats = json.loads((tmp_path / "transform_stats.json").read_text(encoding="utf-8"))
    assert (stats["valid_students"], stats["valid_payments"], stats["rejected_total"]) == (21, 30, 9)
    assert (stats["rejected_students"], stats["rejected_payments"]) == (4, 5)


def test_rerun_gives_same_output(tmp_path):
    extracted = load_extracted(FIXTURES)
    transform(extracted, tmp_path / "a")
    transform(extracted, tmp_path / "b")
    for name in ("valid_students.csv", "valid_payments.csv", "rejected.csv"):
        assert (tmp_path / "a" / name).read_bytes() == (tmp_path / "b" / name).read_bytes()


def test_cli(tmp_path, capsys):
    assert t.main([str(FIXTURES), str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "Hợp lệ: 21 SV, 30 TT" in out and "Loại: 9" in out
