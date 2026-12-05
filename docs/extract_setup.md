# Hướng dẫn chạy Extract

## Chuẩn bị môi trường

Dùng Python 3.14.5 và MySQL 8.4. Mở PowerShell tại thư mục gốc dự án, kích hoạt `.venv` và cài thư viện:

```powershell
python -m pip install -r requirements.txt
```

## Dựng dữ liệu nguồn

1. Trong MySQL Workbench, chạy `sql/create_source.sql` trên kết nối MySQL thử nghiệm.
2. Nếu bảng đang trống, chạy `sql/seed_source.sql`. Nếu cần thay bộ mẫu cũ, xác nhận đang ở máy chủ thử nghiệm cục bộ và bảng chỉ chứa dữ liệu giả lập. Dùng tài khoản quản trị để chạy `TRUNCATE TABLE finance_src.payments;`, sau đó chạy ngay `sql/seed_source.sql` trong Workbench. `TRUNCATE` xóa toàn bộ dòng trong bảng và không thể rollback.
3. Chạy truy vấn dưới đây. Kỳ vọng `total = 35` và `ma_khac_nhau = 33`. Hai mã lặp theo bộ mẫu là `P0003` và `P0004`.
4. Tệp `data/students.csv` đi kèm có 25 hồ sơ giả lập.

```sql
SELECT COUNT(*) AS total,
       COUNT(DISTINCT payment_id) AS ma_khac_nhau
FROM finance_src.payments;
```

## Cấp tài khoản nguồn chỉ đọc

Chạy các câu sau bằng tài khoản quản trị trên MySQL cục bộ. Thay các chuỗi minh họa bằng mật khẩu do người vận hành tự đặt. Hai định danh host xử lý cả kết nối được nhận diện theo `127.0.0.1` lẫn `localhost`.

```sql
CREATE USER IF NOT EXISTS 'etl_source_reader'@'127.0.0.1'
    IDENTIFIED BY '<mat_khau_tu_dat>';
CREATE USER IF NOT EXISTS 'etl_source_reader'@'localhost'
    IDENTIFIED BY '<mat_khau_tu_dat>';

GRANT SELECT ON finance_src.payments TO 'etl_source_reader'@'127.0.0.1';
GRANT SELECT ON finance_src.payments TO 'etl_source_reader'@'localhost';
SHOW GRANTS FOR 'etl_source_reader'@'127.0.0.1';
SHOW GRANTS FOR 'etl_source_reader'@'localhost';
```

Nếu tài khoản đã tồn tại, `CREATE USER IF NOT EXISTS` giữ lại mật khẩu hiện có. Kiểm tra quyền thực tế của cả hai tài khoản. Extract chỉ cần quyền `SELECT` trên bảng nguồn. Sao chép `.env.example` thành `.env` nếu chưa có, rồi điền cấu hình của máy đang chạy. Giữ mật khẩu trong `.env` cục bộ. Sau khi kết nối, Extract đặt phiên MySQL ở chế độ `READ ONLY`.

`.env.example` có hai nhóm `SOURCE_DB_*` và `TARGET_DB_*`. Khi chạy
Extract, chỉ cần cấu hình nhóm `SOURCE_DB_*` trong `.env`. Nhóm
`TARGET_DB_*` dành cho Load. Giữ các dòng mật khẩu trong tệp mẫu trống.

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
python -m pytest -q
pytest -q
```

Cả hai lệnh cho kết quả `91 passed` trên Python 3.14.5 sau khi gộp
`develop` tại `e905696`. Xem [bàn giao Extract đợt 3](extract_handover.md)
để đối chiếu kết quả kiểm thử và lượt chạy MySQL thật. TC06 thuộc H6.

## Kiểm tra tích hợp với Transform

Chạy Extract rồi dùng đúng đường dẫn `Output:` vừa in ra để chạy Transform
và ghi kết quả vào thư mục con `transform`:

```powershell
$runDir = 'runs\<run_id>'
python -m etl.transform $runDir (Join-Path $runDir 'transform')
Get-Content (Join-Path $runDir 'transform\transform_stats.json')
```

Với bộ mẫu 25 hồ sơ và 35 khoản thanh toán, đối chiếu 21 sinh viên hợp lệ,
30 khoản hợp lệ và 9 bản ghi loại. Kiểm tra `valid_students.csv`,
`valid_payments.csv` và `rejected.csv` trong thư mục con `transform`.
Chụp kết quả truy vấn đếm trong Workbench, terminal chạy Extract và Transform.
Giữ mật khẩu và nội dung `.env` ngoài ảnh.

Xem [so sánh các cách triển khai ETL](e13_python_script.md) cho nội dung E13.

## Chạy toàn luồng bằng CLI

Sau khi dựng cơ sở dữ liệu đích và điền nhóm TARGET_DB_* vào .env, chạy:

```powershell
.\.venv\Scripts\python.exe -m etl run --students data/students.csv
$LASTEXITCODE
```

Dùng run_id trong kết quả để mở runs/<run_id>/summary.json. Xem
[hướng dẫn CLI và nghiệm thu](cli_run.md) để tra trạng thái, mã thoát và
cách đối chiếu kết quả trên MySQL.
