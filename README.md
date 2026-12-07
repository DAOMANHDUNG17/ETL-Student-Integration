# ETL Student Integration

Bài tập lớn môn **Nhập môn tích hợp hệ thống** – Chủ đề 02: *Đồng bộ và chuẩn hóa dữ liệu sinh viên bằng quy trình ETL*.
Học viện Công nghệ Bưu chính Viễn thông – Viện Khoa học Kỹ thuật Bưu điện. Giảng viên: TS. Nguyễn Huy Trung.

Chương trình Python đọc **hồ sơ sinh viên từ tệp CSV** và **khoản thanh toán từ MySQL**, chuẩn hóa mã sinh viên, ngày và số tiền, loại bản ghi sai hoặc trùng (có nhật ký lý do), rồi nạp vào CSDL tổng hợp `etl_reporting`. Chạy lại nhiều lần không tạo dữ liệu trùng.

## Nhóm

| Thành viên | Mã SV | Phụ trách |
|---|---|---|
| Đào Mạnh Dũng (nhóm trưởng) | B24DCCC077 | Transform, hợp đồng dữ liệu, tích hợp, nghiên cứu Apache NiFi |
| Phan Anh Hải | B24DCCC101 | Extract, CLI, phương án Python Script |
| Nguyễn Hữu Hùng | B24DCCC134 | Load, CSDL đích, nghiên cứu AWS Glue |

## Kết quả

| Chỉ số | Giá trị |
|---|---|
| Đầu vào | 25 sinh viên (CSV) + 35 thanh toán (MySQL) = 60 bản ghi giả lập |
| Hợp lệ / bị loại | 21 + 30 = 51 / 9 (ghi trong `rejected.csv`) |
| Lần chạy 1 trên đích rỗng | thêm 51, sửa 0, giữ 0 |
| Lần chạy 2 cùng dữ liệu | thêm 0, sửa 0, giữ 51 |
| Kiểm thử | 119 unit test pass; TC01–TC07 đạt trên MySQL 8.4.13 |

Chi tiết: [docs/test-report.md](docs/test-report.md).

## Công nghệ

Python 3.14.5, MySQL 8.4 LTS, mysql-connector-python 26.10.0, python-dotenv 1.2.4, pytest 9.2.0.

## Cấu trúc

```
data/students.csv        25 hồ sơ sinh viên giả lập
sql/create_source.sql    tạo finance_src.payments
sql/seed_source.sql      nạp 35 dòng thanh toán mẫu
sql/create_target.sql    tạo etl_reporting (students, payments, v_student_payment_summary)
etl/config.py            kết nối nguồn chỉ đọc
etl/extract.py           Extract
etl/transform.py         Transform
etl/load.py              Load (upsert, một giao dịch, COMMIT_UNKNOWN)
etl/__main__.py          CLI: python -m etl run
tests/                   119 ca kiểm thử pytest
docs/                    hợp đồng dữ liệu, thiết kế, kiểm thử, so sánh công cụ
```

## Cài đặt và chạy (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

1. Trong MySQL Workbench (tài khoản quản trị) chạy `sql/create_source.sql`, `sql/seed_source.sql`, `sql/create_target.sql`.
2. Tạo tài khoản `etl_source_reader` (chỉ SELECT) và `etl_target_writer` (SELECT, INSERT, UPDATE): xem [docs/extract_setup.md](docs/extract_setup.md) và [docs/load_setup.md](docs/load_setup.md).
3. Sao chép `.env.example` thành `.env`, điền mật khẩu. **Không commit `.env`.**
4. Chạy:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m etl run --students data/students.csv
$LASTEXITCODE
```

Mỗi lần chạy tạo `runs/<run_id>/` gồm `extract_*.jsonl`, `valid_*.csv`, `rejected.csv`, `transform_stats.json`, `summary.json`. Mã thoát: 0 thành công, 1 lỗi, 2 sai tham số, 3 `COMMIT_UNKNOWN`. Xem [docs/cli_run.md](docs/cli_run.md).

## Tài liệu

| Tài liệu | Nội dung |
|---|---|
| [docs/intent.md](docs/intent.md) | Mục tiêu, phạm vi, tiêu chí thành công |
| [docs/spec.md](docs/spec.md) | Yêu cầu và quy tắc nghiệp vụ |
| [docs/data_contract.md](docs/data_contract.md) | Hợp đồng dữ liệu v1.1 (Approved) |
| [docs/design.md](docs/design.md) | Kiến trúc và quyết định thiết kế |
| [docs/transform_design.md](docs/transform_design.md), [docs/load_design.md](docs/load_design.md), [docs/load_erd.md](docs/load_erd.md) | Thiết kế module |
| [docs/tasks.md](docs/tasks.md) | Phân công và trạng thái |
| [docs/test-report.md](docs/test-report.md), [docs/progress.md](docs/progress.md) | Kiểm thử và tiến độ |
| [docs/ly_thuyet_etl.md](docs/ly_thuyet_etl.md) | Cơ sở lý thuyết |
| [docs/e13_python_script.md](docs/e13_python_script.md), [docs/t15_apache_nifi.md](docs/t15_apache_nifi.md), [docs/l15_aws_glue.md](docs/l15_aws_glue.md), [docs/c07_so_sanh_cong_cu.md](docs/c07_so_sanh_cong_cu.md) | So sánh Python Script, Apache NiFi, AWS Glue |

Dữ liệu trong dự án là dữ liệu giả lập, không phải thông tin cá nhân thật.
