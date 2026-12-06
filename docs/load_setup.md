# Hướng dẫn cài đặt CSDL đích và tài khoản ghi (Module Load)

> Căn cứ: `docs/data_contract.md` v1.0 (mục 6 và mục 9), `AGENTS.md`.
> Lưu ý bảo mật: **Không** ghi mật khẩu thật vào tài liệu này hay bất kỳ file nào trong repository. Thay `<MAT_KHAU>` bằng mật khẩu cục bộ khi thực thi trên máy của bạn.
> **Cảnh báo:** Chỉ gõ mật khẩu khi thấy `Enter password:`. Không gõ mật khẩu thẳng vào dòng lệnh PowerShell, vì nó sẽ bị lưu trong lịch sử lệnh.

---

## Nếu chưa có lệnh `mysql`

Nếu PowerShell báo không tìm thấy lệnh `mysql`, thêm thư mục `bin` của MySQL Server 8.4 vào `PATH` trong phiên hiện tại rồi kiểm tra lại:

```powershell
$env:Path += ";C:\Program Files\MySQL\MySQL Server 8.4\bin"
mysql --version
```

---

## 1. Dựng CSDL đích, bảng và view báo cáo (G1)

Mở PowerShell **tại thư mục gốc repo** (`D:\ETL-Student-Integration`) trước khi chạy `source sql/create_target.sql`.

Kết nối MySQL bằng tài khoản quản trị (`root`) để chạy script `sql/create_target.sql` (idempotent — chạy lại nhiều lần không báo lỗi):

```powershell
mysql --default-character-set=utf8mb4 -h 127.0.0.1 -P 3306 -u root -p -e "source sql/create_target.sql"
```

### Kiểm tra cấu trúc bảng và khóa ngoại

```powershell
mysql --default-character-set=utf8mb4 -h 127.0.0.1 -P 3306 -u root -p -e "SHOW CREATE TABLE etl_reporting.students\G"
mysql --default-character-set=utf8mb4 -h 127.0.0.1 -P 3306 -u root -p -e "SHOW CREATE TABLE etl_reporting.payments\G"
```

Kết quả mong đợi:
- Cả 2 bảng dùng `ENGINE=InnoDB` và `DEFAULT CHARSET=utf8mb4`.
- Bảng `payments` có `CONSTRAINT fk_payments_student FOREIGN KEY (student_id) REFERENCES students (student_id)`.

### Kiểm tra view `v_student_payment_summary` bằng dữ liệu tạm

Kết nối với `--default-character-set=utf8mb4` để chèn tên tiếng Việt không lỗi font:

```powershell
mysql --default-character-set=utf8mb4 -h 127.0.0.1 -P 3306 -u root -p
```

Sau đó chạy các câu lệnh SQL sau trong phiên MySQL:

```sql
INSERT INTO etl_reporting.students VALUES
    ('SV0001', 'Nguyễn Văn An', 'D24HTTT01'),
    ('SV0021', 'Châu Bảo Trâm', 'D24HTTT02');

INSERT INTO etl_reporting.payments VALUES
    ('P0001', 'SV0001', '2026-09-01', 1500000),
    ('P0002', 'SV0001', '2026-09-15', 500000);

SELECT * FROM etl_reporting.v_student_payment_summary;

-- Dọn dữ liệu tạm sau khi kiểm tra
DELETE FROM etl_reporting.payments;
DELETE FROM etl_reporting.students;
```

Kết quả mong đợi:
- `SV0001`: `payment_count = 2`, `total_amount_vnd = 2000000`.
- `SV0021`: `payment_count = 0`, `total_amount_vnd = 0` (không phải `NULL`).

### Kiểm tra ràng buộc khóa ngoại (FK)

```sql
INSERT INTO etl_reporting.payments VALUES
    ('P9999', 'SV9999', '2026-09-01', 100000);
```

Kết quả mong đợi: MySQL từ chối với mã lỗi **1452** (`Cannot add or update a child row: a foreign key constraint fails`).

---

## 2. Tạo tài khoản ghi riêng cho Load (G2)

Theo `docs/data_contract.md` mục 9, tài khoản đọc nguồn (`etl_source_reader` trên `finance_src`) và tài khoản ghi đích (`etl_target_writer` trên `etl_reporting`) phải tách biệt hoàn toàn.

Tài khoản `etl_target_writer` được tạo cho cả `@'localhost'` và `@'127.0.0.1'` và **chỉ** được cấp quyền `SELECT, INSERT, UPDATE` trên `etl_reporting.*` (**không cấp `DELETE`** để đảm bảo quy tắc không xóa bản ghi vắng mặt/bị loại).

### Cách 1 (khuyến nghị): Tạo tài khoản bằng PowerShell không cần sửa tay

Cách này hỏi mật khẩu bằng dấu `*` và không lưu mật khẩu vào lịch sử lệnh PowerShell:

```powershell
$s = Read-Host "Mat khau etl_target_writer" -AsSecureString
$W = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s))
"CREATE USER IF NOT EXISTS 'etl_target_writer'@'localhost' IDENTIFIED BY '$W'; CREATE USER IF NOT EXISTS 'etl_target_writer'@'127.0.0.1' IDENTIFIED BY '$W'; GRANT SELECT, INSERT, UPDATE ON etl_reporting.* TO 'etl_target_writer'@'localhost'; GRANT SELECT, INSERT, UPDATE ON etl_reporting.* TO 'etl_target_writer'@'127.0.0.1';" | mysql --default-character-set=utf8mb4 -h 127.0.0.1 -P 3306 -u root -p
Remove-Variable s,W
```

> Lưu ý: Mật khẩu không dùng dấu `'` hoặc `\`. Khi hỏi `Enter password:` thì nhập mật khẩu **root**.

### Cách 2: Chạy trực tiếp câu lệnh SQL (nhớ thay `<MAT_KHAU>`)

Chạy các lệnh sau bằng tài khoản `root` (thay `<MAT_KHAU>` bằng mật khẩu cục bộ của bạn — không giữ nguyên chuỗi mẫu `<MAT_KHAU>`):

```sql
CREATE USER IF NOT EXISTS 'etl_target_writer'@'localhost'
    IDENTIFIED BY '<MAT_KHAU>';

CREATE USER IF NOT EXISTS 'etl_target_writer'@'127.0.0.1'
    IDENTIFIED BY '<MAT_KHAU>';

GRANT SELECT, INSERT, UPDATE
    ON etl_reporting.*
    TO 'etl_target_writer'@'localhost';

GRANT SELECT, INSERT, UPDATE
    ON etl_reporting.*
    TO 'etl_target_writer'@'127.0.0.1';
```

### Đổi mật khẩu tài khoản ghi

Khi cần đổi mật khẩu cho `etl_target_writer` mà không lưu vào lịch sử lệnh:

```powershell
$s = Read-Host "Mat khau moi cho etl_target_writer" -AsSecureString
$W = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s))
"ALTER USER 'etl_target_writer'@'localhost' IDENTIFIED BY '$W'; ALTER USER 'etl_target_writer'@'127.0.0.1' IDENTIFIED BY '$W';" | mysql --default-character-set=utf8mb4 -h 127.0.0.1 -P 3306 -u root -p
Remove-Variable s,W
```

> Lưu ý: Mật khẩu không dùng dấu `'` hoặc `\`. Khi hỏi `Enter password:` thì nhập mật khẩu **root**.

### Kiểm tra phân quyền (`SHOW GRANTS`)

```powershell
mysql --default-character-set=utf8mb4 -h 127.0.0.1 -P 3306 -u root -p -e "SHOW GRANTS FOR 'etl_target_writer'@'localhost';"
mysql --default-character-set=utf8mb4 -h 127.0.0.1 -P 3306 -u root -p -e "SHOW GRANTS FOR 'etl_target_writer'@'127.0.0.1';"
```

Kết quả mong đợi cho cả hai tài khoản:
- `GRANT USAGE ON *.* TO ...`
- `GRANT SELECT, INSERT, UPDATE ON \`etl_reporting\`.* TO ...`
- **Không** có quyền `DELETE`, `DROP`, `ALTER` hay quyền trên `finance_src`.

### Kiểm tra từ chối quyền `DELETE`

Đăng nhập bằng `etl_target_writer` và thử lệnh `DELETE`:

```powershell
mysql --default-character-set=utf8mb4 -h 127.0.0.1 -P 3306 -u etl_target_writer -p -e "DELETE FROM etl_reporting.payments;"
```

Kết quả mong đợi: MySQL từ chối với lỗi **1142** (`DELETE command denied to user 'etl_target_writer'`).

---

## 3. Cấu hình biến môi trường cục bộ (`.env`)

1. Sao chép `.env.example` thành `.env` tại thư mục gốc dự án (`.env` đã nằm trong `.gitignore` và **tuyệt đối không** được commit lên Git).
2. Điền thông tin kết nối đích tương ứng với máy cục bộ:

```env
TARGET_DB_HOST=127.0.0.1
TARGET_DB_PORT=3306
TARGET_DB_NAME=etl_reporting
TARGET_DB_USER=etl_target_writer
TARGET_DB_PASSWORD=<MAT_KHAU>
```

> Quy ước đặt tên `TARGET_DB_*` đồng bộ trực tiếp với nhóm biến nguồn `SOURCE_DB_*` (`SOURCE_DB_HOST`, `SOURCE_DB_PORT`, `SOURCE_DB_NAME`, `SOURCE_DB_USER`, `SOURCE_DB_PASSWORD`) của module Extract.

---

## 4. Kiểm thử module Load với MySQL thật (G8b — Bước A–F)

Dùng bộ dữ liệu mẫu chuẩn `tests/fixtures/transform/` (ra 21 SV + 30 TT hợp lệ, 9 bản ghi loại). Thư mục `runs/` đã nằm trong `.gitignore`, tuyệt đối không commit.

Trước khi chạy, đảm bảo đã cài đủ thư viện và pass toàn bộ unit test:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
```

### Bước A. Làm rỗng CSDL đích (dùng `root`)

> Tài khoản `etl_target_writer` không có quyền `DELETE` (đúng thiết kế), nên bước dọn bảng đích trước khi test dùng `root`.

```powershell
mysql --default-character-set=utf8mb4 -h 127.0.0.1 -P 3306 -u root -p -e "DELETE FROM etl_reporting.payments; DELETE FROM etl_reporting.students; SELECT (SELECT COUNT(*) FROM etl_reporting.students) AS sv, (SELECT COUNT(*) FROM etl_reporting.payments) AS tt;"
```

Mong đợi: `sv = 0`, `tt = 0`.

### Bước B. TC07 — Lỗi ghi thanh toán → rollback, đích vẫn rỗng

```powershell
@'
from datetime import date
from etl.load import connect_target, load
lo_loi = {
    "students": [{"student_id": "SV0001", "full_name": "Nguyễn Văn An", "class_code": "D24HTTT01"}],
    "payments": [{"payment_id": "P0001", "student_id": "SV9999", "paid_on": date(2026, 9, 1), "amount_vnd": 8500000}],
}
with connect_target() as conn:
    try:
        load(lo_loi, conn)
        print("KHONG LOI - SAI")
    except Exception as exc:
        print("Loi:", type(exc).__name__, exc)
'@ | .\.venv\Scripts\python.exe -
mysql --default-character-set=utf8mb4 -h 127.0.0.1 -P 3306 -u root -p -e "SELECT (SELECT COUNT(*) FROM etl_reporting.students) AS sv, (SELECT COUNT(*) FROM etl_reporting.payments) AS tt;"
```

Mong đợi: in `Loi: IntegrityError 1452 ...`; kiểm tra đích vẫn `sv = 0`, `tt = 0` (`SV0001` đã bị rollback).

### Bước C. TC01 + TC03 — Chạy lần 1 trên đích rỗng

Lưu đoạn script dùng chung vào biến `$chay` để dùng cho Bước C, D, E, F:

```powershell
$chay = @'
import sys
from etl.transform import transform, load_extracted
from etl.load import connect_target, load
t = transform(load_extracted(sys.argv[1]), sys.argv[2])
print("Hop le:", len(t["students"]), "SV,", len(t["payments"]), "TT; Loai:", len(t["rejected"]))
with connect_target() as conn:
    print("Load:", load(t, conn))
'@
$chay | .\.venv\Scripts\python.exe - tests\fixtures\transform runs\load-lan1
mysql --default-character-set=utf8mb4 -h 127.0.0.1 -P 3306 -u root -p -e "SELECT * FROM etl_reporting.v_student_payment_summary WHERE student_id IN ('SV0001','SV0021');"
```

Mong đợi:
- `Hop le: 21 SV, 30 TT; Loai: 9`
- `Load: {'inserted': 51, 'updated': 0, 'unchanged': 0, ...}`
- View: `SV0001 | 2 | 9700000` và `SV0021 | 0 | 0`.

### Bước D. TC04 — Chạy lần 2 cùng dữ liệu

```powershell
$chay | .\.venv\Scripts\python.exe - tests\fixtures\transform runs\load-lan2
mysql --default-character-set=utf8mb4 -h 127.0.0.1 -P 3306 -u root -p -e "SELECT (SELECT COUNT(*) FROM etl_reporting.students) AS sv, (SELECT COUNT(*) FROM etl_reporting.payments) AS tt;"
```

Mong đợi: `Load: {'inserted': 0, 'updated': 0, 'unchanged': 51, ...}`; `sv = 21`, `tt = 30`.

### Bước E. TC05 — Đổi `P0001` từ `8500000` thành `8600000` rồi chạy lại

```powershell
New-Item -ItemType Directory runs\tc05-src -Force | Out-Null
Copy-Item tests\fixtures\transform\extract_students.jsonl runs\tc05-src\
$lines = (Get-Content tests\fixtures\transform\extract_payments.jsonl -Encoding UTF8) -replace '"amount_raw": "8500000"', '"amount_raw": "8600000"'
[IO.File]::WriteAllLines("$PWD\runs\tc05-src\extract_payments.jsonl", $lines)
Select-String -Path runs\tc05-src\extract_payments.jsonl -Pattern '"P0001"'
$chay | .\.venv\Scripts\python.exe - runs\tc05-src runs\load-tc05
mysql --default-character-set=utf8mb4 -h 127.0.0.1 -P 3306 -u root -p -e "SELECT * FROM etl_reporting.v_student_payment_summary WHERE student_id = 'SV0001';"
```

Mong đợi:
- Dòng `P0001` có `"amount_raw": "8600000"`.
- `Load: {'inserted': 0, 'updated': 1, 'unchanged': 50, ...}`.
- View: `SV0001 | 2 | 9800000`.

### Bước F. Trả đích về dữ liệu chuẩn

```powershell
$chay | .\.venv\Scripts\python.exe - tests\fixtures\transform runs\load-tralai
```

Mong đợi: `Load: {'inserted': 0, 'updated': 1, 'unchanged': 50, ...}` (`P0001` trở lại `8500000`).
