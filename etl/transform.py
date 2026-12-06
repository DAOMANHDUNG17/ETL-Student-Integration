"""Transform: chuẩn hóa, kiểm tra và lọc trùng dữ liệu sinh viên + thanh toán.

Giao diện theo docs/data_contract.md mục 5:
    transform(extracted, run_dir) -> {"students": [...], "payments": [...], "rejected": [...]}

Transform không kết nối CSDL và không import code Extract. Đầu vào là dict
Extract trả về (hoặc đọc lại từ extract_*.jsonl bằng load_extracted()).
Quy tắc chi tiết: docs/transform_design.md (DOC-02).
"""

import csv
import datetime
import json
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

# Giá trị cột "source" trong rejected.csv (dùng để đếm rejected_students / rejected_payments)
SOURCE_STUDENTS = "students"
SOURCE_PAYMENTS = "payments"

# Giới hạn theo contract mục 5 và schema Load mục 6
FULL_NAME_MAX = 120
CLASS_CODE_MAX = 20
AMOUNT_MIN = 1
AMOUNT_MAX = 999_999_999_999
YEAR_MIN = 1000
YEAR_MAX = 9999

# Mã lý do loại
MISSING_REQUIRED = "MISSING_REQUIRED"
INVALID_STUDENT_ID = "INVALID_STUDENT_ID"
INVALID_PAYMENT_ID = "INVALID_PAYMENT_ID"
INVALID_FULL_NAME = "INVALID_FULL_NAME"
INVALID_CLASS_CODE = "INVALID_CLASS_CODE"
INVALID_DATE = "INVALID_DATE"
DATE_OUT_OF_RANGE = "DATE_OUT_OF_RANGE"
INVALID_AMOUNT = "INVALID_AMOUNT"
AMOUNT_OUT_OF_RANGE = "AMOUNT_OUT_OF_RANGE"
DUPLICATE_IDENTICAL = "DUPLICATE_IDENTICAL"
DUPLICATE_CONFLICT = "DUPLICATE_CONFLICT"
STUDENT_NOT_IN_BATCH = "STUDENT_NOT_IN_BATCH"

STUDENT_FIELDS = ("student_id", "full_name", "class_code")
PAYMENT_FIELDS = ("payment_id", "student_id", "paid_on", "amount_vnd")
REJECTED_FIELDS = ("source", "source_row_id", "record_key", "reason_code", "reason_detail")

_STUDENT_ID_RE = re.compile(r"SV[- ]?(\d{4})")
_PAYMENT_ID_RE = re.compile(r"P[- ]?(\d{4})")
_ISO_DATE_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")
_VN_DATE_RE = re.compile(r"(\d{2})/(\d{2})/(\d{4})")
_INTEGER_RE = re.compile(r"-?\d+")


class RowError(Exception):
    """Lỗi dữ liệu của một dòng: có mã lý do và diễn giải."""

    def __init__(self, code, detail):
        super().__init__(detail)
        self.code = code
        self.detail = detail


# ---------------------------------------------------------------- chuẩn hóa từng trường

def _text(value):
    """Giá trị thô -> chuỗi đã cắt khoảng trắng hai đầu ("" nếu None)."""
    if value is None:
        return ""
    return str(value).strip()


def _require(value, field):
    text = _text(value)
    if not text:
        raise RowError(MISSING_REQUIRED, f"Thiếu {field}")
    return text


def _normalize_code(value, field, pattern, prefix, code):
    text = _require(value, field).upper()
    match = pattern.fullmatch(text)
    if not match:
        raise RowError(code, f"{field} '{_text(value)}' không đúng dạng {prefix}+4 chữ số")
    return f"{prefix}{match.group(1)}"


def normalize_student_id(value, field="ma_sv"):
    """' sv-0001 ' -> 'SV0001'. Không tự thêm số 0: 'SV01' bị loại."""
    return _normalize_code(value, field, _STUDENT_ID_RE, "SV", INVALID_STUDENT_ID)


def normalize_payment_id(value, field="payment_id"):
    """'p-0001' -> 'P0001'."""
    return _normalize_code(value, field, _PAYMENT_ID_RE, "P", INVALID_PAYMENT_ID)


def _clean_words(value):
    """Unicode NFC + gộp nhiều khoảng trắng thành một."""
    return " ".join(unicodedata.normalize("NFC", _text(value)).split())


def normalize_full_name(value, field="ho_ten"):
    _require(value, field)
    name = _clean_words(value)
    if len(name) > FULL_NAME_MAX:
        raise RowError(INVALID_FULL_NAME, f"{field} dài {len(name)} ký tự, tối đa {FULL_NAME_MAX}")
    return name


def normalize_class_code(value, field="lop"):
    _require(value, field)
    class_code = _clean_words(value).upper()
    if len(class_code) > CLASS_CODE_MAX:
        raise RowError(
            INVALID_CLASS_CODE, f"{field} dài {len(class_code)} ký tự, tối đa {CLASS_CODE_MAX}"
        )
    return class_code


def parse_date(value, field="paid_on_raw"):
    """Chỉ nhận YYYY-MM-DD hoặc DD/MM/YYYY (có số 0 đầu); ngày phải có thật."""
    text = _require(value, field)
    if match := _ISO_DATE_RE.fullmatch(text):
        year, month, day = match.groups()
    elif match := _VN_DATE_RE.fullmatch(text):
        day, month, year = match.groups()
    else:
        raise RowError(INVALID_DATE, f"{field} '{text}' không đúng dạng YYYY-MM-DD hoặc DD/MM/YYYY")
    year, month, day = int(year), int(month), int(day)
    if not YEAR_MIN <= year <= YEAR_MAX:
        raise RowError(DATE_OUT_OF_RANGE, f"{field} '{text}' có năm ngoài {YEAR_MIN}-{YEAR_MAX}")
    try:
        return datetime.date(year, month, day)
    except ValueError:
        raise RowError(INVALID_DATE, f"{field} '{text}' không phải ngày có thật") from None


def parse_amount(value, field="amount_raw"):
    """Chỉ nhận số nguyên viết liền (không dấu chấm/phẩy, không ký hiệu tiền)."""
    text = _require(value, field)
    if not _INTEGER_RE.fullmatch(text):
        raise RowError(INVALID_AMOUNT, f"{field} '{text}' không phải số nguyên")
    amount = int(text)
    if not AMOUNT_MIN <= amount <= AMOUNT_MAX:
        raise RowError(
            AMOUNT_OUT_OF_RANGE, f"{field} '{text}' ngoài khoảng {AMOUNT_MIN}-{AMOUNT_MAX}"
        )
    return amount


# ---------------------------------------------------------------- kiểm tra cả dòng

def validate_student(raw):
    """Kiểm tra theo thứ tự cột: ma_sv -> ho_ten -> lop. Lỗi đầu tiên là lý do chính."""
    return {
        "student_id": normalize_student_id(raw.get("ma_sv")),
        "full_name": normalize_full_name(raw.get("ho_ten")),
        "class_code": normalize_class_code(raw.get("lop")),
    }


def validate_payment(raw):
    """Thứ tự: payment_id -> student_code -> paid_on_raw -> amount_raw."""
    return {
        "payment_id": normalize_payment_id(raw.get("payment_id")),
        "student_id": normalize_student_id(raw.get("student_code"), field="student_code"),
        "paid_on": parse_date(raw.get("paid_on_raw")),
        "amount_vnd": parse_amount(raw.get("amount_raw")),
    }


def _reject(source, row_id, key, code, detail):
    return {
        "source": source,
        "source_row_id": row_id,
        "record_key": key,
        "reason_code": code,
        "reason_detail": detail,
    }


def _validate_all(rows, source, raw_key_field, validator, rejected):
    """Trả về danh sách (source_row_id, bản ghi chuẩn hóa) của các dòng hợp lệ."""
    valid = []
    for raw in rows:
        row_id = raw.get("source_row_id")
        try:
            record = validator(raw)
        except RowError as error:
            rejected.append(_reject(source, row_id, _text(raw.get(raw_key_field)), error.code, error.detail))
            continue
        valid.append((row_id, record))
    return valid


def _deduplicate(items, source, key_field, rejected):
    """Gom theo khóa. Trùng hoàn toàn: giữ source_row_id nhỏ nhất. Mâu thuẫn: loại cả nhóm."""
    groups = defaultdict(list)
    for row_id, record in items:
        groups[record[key_field]].append((row_id, record))

    kept = []
    for key, group in groups.items():
        group.sort(key=lambda item: item[0])
        if len(group) == 1:
            kept.append(group[0])
            continue
        row_ids = ", ".join(str(row_id) for row_id, _ in group)
        if all(record == group[0][1] for _, record in group):
            first_id = group[0][0]
            kept.append(group[0])
            for row_id, _ in group[1:]:
                rejected.append(_reject(
                    source, row_id, key, DUPLICATE_IDENTICAL,
                    f"Trùng hoàn toàn với dòng {first_id} (giữ dòng {first_id})",
                ))
        else:
            for row_id, _ in group:
                rejected.append(_reject(
                    source, row_id, key, DUPLICATE_CONFLICT,
                    f"Khóa {key} có dữ liệu khác nhau ở các dòng {row_ids}; loại cả nhóm",
                ))
    kept.sort(key=lambda item: item[0])
    return kept


# ---------------------------------------------------------------- ghi file

def _write_csv(path, fields, rows):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({
                field: value.isoformat() if isinstance(value, datetime.date) else value
                for field, value in row.items()
            })


def build_stats(extracted, result):
    counts = defaultdict(lambda: defaultdict(int))
    for row in result["rejected"]:
        counts[row["source"]][row["reason_code"]] += 1
    return {
        "input_students": len(extracted.get("students", [])),
        "input_payments": len(extracted.get("payments", [])),
        "valid_students": len(result["students"]),
        "valid_payments": len(result["payments"]),
        "rejected_students": sum(counts[SOURCE_STUDENTS].values()),
        "rejected_payments": sum(counts[SOURCE_PAYMENTS].values()),
        "rejected_total": len(result["rejected"]),
        "rejected_by_reason": {
            source: dict(sorted(codes.items())) for source, codes in sorted(counts.items())
        },
    }


# ---------------------------------------------------------------- hàm chính

def transform(extracted, run_dir):
    """Chuẩn hóa + kiểm tra + lọc trùng + kiểm tra tham chiếu; ghi 3 file CSV và thống kê.

    Không sửa `extracted`. Lỗi dữ liệu từng dòng -> rejected; lỗi bất ngờ -> raise.
    """
    rejected = []

    # 1. Kiểm tra từng trường (dòng sai không tham gia lọc trùng)
    students = _validate_all(
        extracted.get("students", []), SOURCE_STUDENTS, "ma_sv",
        validate_student, rejected,
    )
    payments = _validate_all(
        extracted.get("payments", []), SOURCE_PAYMENTS, "payment_id",
        validate_payment, rejected,
    )

    # 2. Lọc trùng trên giá trị đã chuẩn hóa
    students = _deduplicate(students, SOURCE_STUDENTS, "student_id", rejected)
    payments = _deduplicate(payments, SOURCE_PAYMENTS, "payment_id", rejected)

    # 3. Thanh toán phải có sinh viên hợp lệ trong lô này
    valid_ids = {record["student_id"] for _, record in students}
    final_payments = []
    for row_id, record in payments:
        if record["student_id"] in valid_ids:
            final_payments.append((row_id, record))
        else:
            rejected.append(_reject(
                SOURCE_PAYMENTS, row_id, record["payment_id"], STUDENT_NOT_IN_BATCH,
                f"Sinh viên {record['student_id']} không có trong danh sách sinh viên hợp lệ của lô",
            ))

    source_order = {SOURCE_STUDENTS: 0, SOURCE_PAYMENTS: 1}
    rejected.sort(key=lambda row: (source_order[row["source"]], row["source_row_id"]))

    result = {
        "students": [record for _, record in students],
        "payments": [record for _, record in final_payments],
        "rejected": rejected,
    }

    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    _write_csv(run_dir / "valid_students.csv", STUDENT_FIELDS, result["students"])
    _write_csv(run_dir / "valid_payments.csv", PAYMENT_FIELDS, result["payments"])
    _write_csv(run_dir / "rejected.csv", REJECTED_FIELDS, result["rejected"])
    stats = build_stats(extracted, result)
    (run_dir / "transform_stats.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return result


# ---------------------------------------------------------------- chạy riêng để kiểm thử

def load_extracted(extract_dir):
    """Đọc extract_students.jsonl và extract_payments.jsonl do Extract ghi ra."""
    extract_dir = Path(extract_dir)

    def read(name):
        with (extract_dir / name).open(encoding="utf-8") as file:
            return [json.loads(line) for line in file if line.strip()]

    return {
        "students": read("extract_students.jsonl"),
        "payments": read("extract_payments.jsonl"),
    }


def main(argv=None):
    """python -m etl.transform <thư mục có extract_*.jsonl> [thư mục ghi kết quả]"""
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) not in (1, 2):
        print("Cách dùng: python -m etl.transform <thu_muc_extract> [thu_muc_ket_qua]")
        return 2
    extract_dir = Path(argv[0])
    out_dir = Path(argv[1]) if len(argv) == 2 else extract_dir
    extracted = load_extracted(extract_dir)
    result = transform(extracted, out_dir)
    stats = build_stats(extracted, result)
    print(f"Vào: {stats['input_students']} SV, {stats['input_payments']} TT")
    print(f"Hợp lệ: {stats['valid_students']} SV, {stats['valid_payments']} TT")
    print(f"Loại: {stats['rejected_total']} "
          f"(SV {stats['rejected_students']}, TT {stats['rejected_payments']})")
    for row in result["rejected"]:
        print(f"  {row['source']:<8} dòng {row['source_row_id']:>3}  "
              f"{row['reason_code']:<22} {row['record_key']}")
    print(f"Đã ghi: {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
