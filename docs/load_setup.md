# Hướng dẫn cài đặt CSDL đích và tài khoản ghi (Module Load)

> Căn cứ: `docs/data_contract.md` v1.0 (mục 6 và mục 9), `AGENTS.md`.
> Lưu ý bảo mật: **Không** ghi mật khẩu thật vào tài liệu này hay bất kỳ file nào trong repository. Thay `<MAT_KHAU>` bằng mật khẩu cục bộ khi thực thi trên máy của bạn.

---

## 1. Dựng CSDL đích, bảng và view báo cáo (G1)

Kết nối MySQL bằng tài khoản quản trị (`root`) để chạy script `sql/create_target.sql` (idempotent — chạy lại nhiều lần không báo lỗi):

```bash
mysql -h 127.0.0.1 -P 3306 -u root -p -e "source sql/create_target.sql"
```

### Kiểm tra cấu trúc bảng và khóa ngoại

```bash
mysql -h 127.0.0.1 -P 3306 -u root -p -e "SHOW CREATE TABLE etl_reporting.students\G"
mysql -h 127.0.0.1 -P 3306 -u root -p -e "SHOW CREATE TABLE etl_reporting.payments\G"
```

Kết quả mong đợi:
- Cả 2 bảng dùng `ENGINE=InnoDB` và `DEFAULT CHARSET=utf8mb4`.
- Bảng `payments` có `CONSTRAINT fk_payments_student FOREIGN KEY (student_id) REFERENCES students (student_id)`.

### Kiểm tra view `v_student_payment_summary` bằng dữ liệu tạm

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

Chạy các lệnh sau bằng tài khoản `root` (thay `<MAT_KHAU>` bằng mật khẩu cục bộ của bạn):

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

FLUSH PRIVILEGES;
```

### Kiểm tra phân quyền (`SHOW GRANTS`)

```bash
mysql -h 127.0.0.1 -P 3306 -u root -p -e "SHOW GRANTS FOR 'etl_target_writer'@'localhost';"
mysql -h 127.0.0.1 -P 3306 -u root -p -e "SHOW GRANTS FOR 'etl_target_writer'@'127.0.0.1';"
```

Kết quả mong đợi cho cả hai tài khoản:
- `GRANT USAGE ON *.* TO ...`
- `GRANT SELECT, INSERT, UPDATE ON \`etl_reporting\`.* TO ...`
- **Không** có quyền `DELETE`, `DROP`, `ALTER` hay quyền trên `finance_src`.

### Kiểm tra từ chối quyền `DELETE` (tùy chọn xác minh thêm)

Đăng nhập bằng `etl_target_writer` và thử lệnh `DELETE`:

```bash
mysql -h 127.0.0.1 -P 3306 -u etl_target_writer -p -e "DELETE FROM etl_reporting.payments;"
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
