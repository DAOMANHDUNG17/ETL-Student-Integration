# Sơ đồ ERD — CSDL đích `etl_reporting` (Module Load)

> Căn cứ: `docs/data_contract.md` v1.0 (mục 6) và `sql/create_target.sql`.
> Engine: `InnoDB` · Bộ mã ký tự: `utf8mb4`.

## 1. Sơ đồ quan hệ thực thể (Mermaid)

```mermaid
erDiagram
    students ||--o{ payments : "has (1..0..n)"

    students {
        CHAR_6 student_id PK "NOT NULL, định dạng SV0001"
        VARCHAR_120 full_name "NOT NULL, Unicode NFC"
        VARCHAR_20 class_code "NOT NULL, chữ in hoa"
    }

    payments {
        CHAR_5 payment_id PK "NOT NULL, định dạng P0001"
        CHAR_6 student_id FK "NOT NULL -> students.student_id"
        DATE paid_on "NOT NULL, YYYY-MM-DD"
        DECIMAL_12_0 amount_vnd "NOT NULL, 1..999999999999"
    }
```

## 2. Sơ đồ dạng văn bản (ASCII)

```text
+--------------------------------+            +-----------------------------------+
|            students            |            |             payments              |
+--------------------------------+            +-----------------------------------+
| PK  student_id   CHAR(6)       | 1      0..n| PK  payment_id   CHAR(5)          |
|     full_name    VARCHAR(120)  |-----------<| FK  student_id   CHAR(6)          |
|     class_code   VARCHAR(20)   |            |     paid_on      DATE             |
+--------------------------------+            |     amount_vnd   DECIMAL(12,0)    |
                                              +-----------------------------------+
```

## 3. Mô tả quan hệ và ràng buộc

- **Quan hệ `1 – n` (`students` → `payments`):**
  - Một sinh viên trong bảng `students` có thể có **0, 1 hoặc nhiều** khoản thanh toán trong bảng `payments` (ví dụ `SV0021` chưa có khoản thanh toán nào vẫn tồn tại hợp lệ trong `students`).
  - Mỗi bản ghi trong `payments` bắt buộc tham chiếu tới đúng **1** `student_id` đang tồn tại trong `students` qua khóa ngoại `fk_payments_student` (`FOREIGN KEY (student_id) REFERENCES students(student_id)`).
  - Nếu chèn thanh toán với `student_id` chưa tồn tại trong `students` (ví dụ `SV9999`), MySQL từ chối với lỗi khóa ngoại (`Error 1452`).
- **Thứ tự nạp dữ liệu (Load):** Bắt buộc nạp bảng `students` trước, sau đó mới nạp bảng `payments` trong cùng một transaction.

## 4. Đặc tả chi tiết các bảng

### Bảng `etl_reporting.students`

| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
| --- | --- | --- | --- |
| `student_id` | `CHAR(6)` | `PRIMARY KEY`, `NOT NULL` | Mã sinh viên chuẩn hóa (`SV0001`) |
| `full_name` | `VARCHAR(120)` | `NOT NULL` | Họ và tên sinh viên đã chuẩn hóa |
| `class_code` | `VARCHAR(20)` | `NOT NULL` | Mã lớp đã chuẩn hóa (chữ in hoa) |

### Bảng `etl_reporting.payments`

| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
| --- | --- | --- | --- |
| `payment_id` | `CHAR(5)` | `PRIMARY KEY`, `NOT NULL` | Mã khoản thanh toán chuẩn hóa (`P0001`) |
| `student_id` | `CHAR(6)` | `NOT NULL`, `FOREIGN KEY` → `students(student_id)` | Mã sinh viên đóng tiền |
| `paid_on` | `DATE` | `NOT NULL` | Ngày thanh toán (`YYYY-MM-DD`) |
| `amount_vnd` | `DECIMAL(12,0)` | `NOT NULL` | Số tiền đóng tính bằng VND (số nguyên) |

## 5. View tổng hợp báo cáo `v_student_payment_summary`

View `etl_reporting.v_student_payment_summary` tổng hợp dữ liệu thanh toán theo từng sinh viên (mỗi sinh viên đúng 1 dòng):

| Cột | Nguồn / Biểu thức | Mô tả |
| --- | --- | --- |
| `student_id` | `s.student_id` | Mã sinh viên |
| `full_name` | `s.full_name` | Họ và tên |
| `class_code` | `s.class_code` | Mã lớp |
| `payment_count` | `COUNT(p.payment_id)` | Số khoản đã thanh toán (`0` nếu chưa đóng) |
| `total_amount_vnd` | `COALESCE(SUM(p.amount_vnd), 0)` | Tổng số tiền đã đóng (`0` thay vì `NULL` nếu chưa đóng) |

View sử dụng `LEFT JOIN` từ `students` sang `payments` để đảm bảo các sinh viên chưa có giao dịch thanh toán vẫn xuất hiện trong báo cáo.
