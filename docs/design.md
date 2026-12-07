# Bước 3 — Thiết kế (Design)

## Kiến trúc
- Ứng dụng dòng lệnh Python, 3 module độc lập: `extract.py` → `transform.py` → `load.py`, điều phối bởi `etl/__main__.py`.
- Module trao dữ liệu bằng `dict` trong một tiến trình; `runs/<run_id>/` là nhật ký và minh chứng từng bước.
- Database: MySQL 8.4, nguồn `finance_src`, đích `etl_reporting` (InnoDB, utf8mb4).
- Triển khai: chạy theo lô trên máy Windows, có thể đăng ký Windows Task Scheduler.

## Database schema
| Bảng | Cột chính | Khóa / ràng buộc |
|---|---|---|
| `students` | `student_id` CHAR(6), `full_name` VARCHAR(120), `class_code` VARCHAR(20) | PK `student_id` |
| `payments` | `payment_id` CHAR(5), `student_id` CHAR(6), `paid_on` DATE, `amount_vnd` DECIMAL(12,0) | PK `payment_id`; FK `student_id` → `students` |
| `v_student_payment_summary` | `payment_count`, `total_amount_vnd` | View, LEFT JOIN + COALESCE |

Sơ đồ: [load_erd.md](load_erd.md). SQL: `sql/create_target.sql`.

## Data contract (giao diện module)
| Hàm | Input | Output | Lỗi |
|---|---|---|---|
| `extract(students_path, source_conn, run_dir)` | CSV, kết nối nguồn | `{students, payments}` thô | Dừng lô: thiếu CSV, sai header, lỗi MySQL |
| `transform(extracted, run_dir)` | Kết quả Extract | `{students, payments, rejected}` | Dòng sai → `rejected`; lỗi bất ngờ → dừng lô |
| `load(transformed, target_conn)` | Kết quả Transform | `{inserted, updated, unchanged, by_table}` | Rollback; `CommitUnknownError` |
| `python -m etl run --students <csv>` | CSV, `.env` | `summary.json`, mã thoát 0/1/2/3 | `failed_stage`, `error_message` an toàn |

## Xử lý lỗi và validate
- Dữ liệu sai thì loại từng dòng và chạy tiếp; lỗi hệ thống thì dừng cả lô trước khi ghi đích.
- CLI kiểm tra tệp CSV trước khi mở kết nối nguồn; kết nối đích chỉ mở sau khi Transform xong.
- `error_message` không chứa nội dung lỗi của driver để tránh lộ mật khẩu.

## Quyết định thiết kế
| Ngày | Quyết định | Lý do | Phương án đã loại |
|---|---|---|---|
| 01/12 | ETL theo lô, Python script | Dữ liệu nhỏ, quy tắc cần kiểm thử | NiFi, AWS Glue (xem `c07_so_sanh_cong_cu.md`) |
| 04/12 | Không tự thêm số 0 vào mã | Không đoán thay người dùng | Pad `SV01` → `SV0001` |
| 04/12 | Trùng mâu thuẫn loại cả nhóm | Không biết bản nào đúng | Giữ dòng đầu hoặc dòng cuối |
| 05/12 | Upsert không xóa, tài khoản ghi không có DELETE | Lỗi nguồn tạm thời không làm mất báo cáo | Truncate & load |
| 05/12 | Hai bảng trong một giao dịch, báo `COMMIT_UNKNOWN` | Không để đích nạp dở hoặc báo sai | Commit từng bảng |
| 05/12 | TC03/TC05 theo dữ liệu mẫu (9.700.000 / 9.800.000) | Giữ bộ dữ liệu giả lập thực tế | Sửa dữ liệu cho khớp số cũ |

Kiến trúc chi tiết: chương 3 của báo cáo nhóm.

## Cổng duyệt
- [x] Cả nhóm thống nhất schema và API trước khi chia module
