# Hướng dẫn chạy Extract

## Chuẩn bị môi trường

Dùng Python 3.14.5 và MySQL 8.4. Mở PowerShell tại thư mục gốc dự án, kích hoạt `.venv` và cài thư viện:

```powershell
python -m pip install -r requirements.txt
```

## Dựng dữ liệu nguồn

1. Trong MySQL Workbench, chạy `sql/create_source.sql` trên kết nối MySQL thử nghiệm.
2. Nếu bảng `finance_src.payments` đang trống, chạy `sql/seed_source.sql`.
3. Chạy `SELECT COUNT(*) FROM finance_src.payments;` và kiểm tra kết quả là 35.
4. Tệp `data/students.csv` đi kèm có 25 hồ sơ giả lập.

Sao chép `.env.example` thành `.env` nếu chưa có. Điền thông tin MySQL trên máy đang chạy, dùng tài khoản có quyền `SELECT` trên `finance_src.payments`. Giữ `.env` trên máy.

## Chạy Extract độc lập

Dán cả khối sau vào PowerShell ở thư mục gốc dự án:

```powershell
@'
from pathlib import Path
from uuid import uuid4

from etl.config import connect_source
from etl.extract import extract

run_dir = Path("runs") / f"extract-{uuid4().hex[:12]}"
with connect_source() as connection:
    result = extract("data/students.csv", connection, run_dir)

print("Students:", len(result["students"]))
print("Payments:", len(result["payments"]))
print("Output:", run_dir)
'@ | python -
```

Kết quả mong đợi là 25 sinh viên và 35 khoản thanh toán. Thư mục đầu ra chứa
`extract_students.jsonl` và `extract_payments.jsonl`. Các bản ghi giữ nguyên
giá trị nguồn và có `source_row_id` để truy vết.

## Kiểm thử và kết quả thực tế

```powershell
python -m pytest -q tests/test_extract.py
```

Lượt chạy MySQL thật `extract-5ce3f54a68a3` đã xuất 25 dòng sinh viên và
35 dòng thanh toán. Lượt kiểm thử module ghi nhận `4 passed in 0.06s`.
Ca TC06 sẽ được thực hiện khi CLI tích hợp đã sẵn sàng.