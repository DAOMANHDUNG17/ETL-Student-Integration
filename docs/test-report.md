# Bước 5–6 — Báo cáo kiểm thử

> Dự án: ETL Student Integration (Topic 02) · Phiên bản code: `develop` @ `af4d143` (06/12/2026)
> Căn cứ: `docs/data_contract.md` v1.0 (mục 6, 7, 8), Bảng phân công TC01–TC07, các file review trong `docs/reviews/` (project).
> Quy ước trạng thái: PASS / PARTIAL / FAIL / BLOCKED. Chỉ ghi PASS khi có minh chứng.

## 1. Môi trường kiểm thử

| Ký hiệu | Mô tả | Dùng cho |
|---|---|---|
| **local** | Máy Dũng: Windows, PowerShell 5.1, Python 3.14.5 (venv), pytest 9.2.0, mysql-connector-python 26.10.0, python-dotenv 1.2.4, **MySQL 8.4.13 Community Server** (service `MySQL84`, 127.0.0.1:3306) | Kiểm thử tích hợp chính thức (TC01–TC07) |
| **cloud** | Container của Claude: Linux, Python 3.13.18, pytest 9.2.0, MySQL 8.0.46 | Kiểm tra chéo trước khi chạy local |
| **mock** | Unit test dùng đối tượng giả lập, không cần MySQL | 119 unit test |

Dữ liệu: **giả lập** (không phải thông tin thật) — `data/students.csv` 25 dòng + `finance_src.payments` 35 dòng (`sql/seed_source.sql`) = **60 bản ghi đầu vào**.
Tài khoản: `etl_source_reader` (chỉ SELECT, phiên READ ONLY) và `etl_target_writer` (SELECT, INSERT, UPDATE; không DELETE). Mật khẩu chỉ nằm trong `.env` cục bộ, không commit.

## 2. Unit test (mock)

| Bộ test | Số test | Phạm vi |
|---|---:|---|
| `tests/test_config.py` | 4 | Kết nối nguồn: thiếu biến, read-only |
| `tests/test_extract.py` | 4 | Đọc CSV, ghi JSONL |
| `tests/test_extract_csv_boundaries.py` | 4 | Header, thiếu/thừa cột, xuống dòng trong ngoặc kép |
| `tests/test_transform.py` | 79 | Chuẩn hóa mã, ngày, tiền, họ tên, lớp; lọc trùng; tham chiếu; ghi CSV |
| `tests/test_load.py` | 17 | Thêm/sửa/giữ nguyên, không DELETE, thứ tự SV trước TT, rollback, COMMIT_UNKNOWN, `connect_target` |
| `tests/test_cli.py` | 11 | `summary.json`, 4 trạng thái, TC06, đóng kết nối, mã thoát |
| **Tổng** | **119** | |

Kết quả: `python -m pytest -q` → **119 passed**; `pytest -q` → **119 passed** (local 06/12/2026; cloud 06/12/2026).

## 3. Kiểm thử tích hợp TC01–TC07

| Mã test | Yêu cầu | Môi trường | Các bước | Kết quả mong đợi | Kết quả thực tế | Minh chứng | Trạng thái |
|---|---|---|---|---|---|---|---|
| TC01 | Contract mục 8: lần chạy đầu trên đích rỗng | local | Làm rỗng `etl_reporting` bằng root; `python -m etl run --students data/students.csv` | Vào 60 (25 SV + 35 TT); hợp lệ 51 (21 + 30); loại 9; thêm 51 / sửa 0 / giữ 0; `SUCCESS_WITH_REJECTS`; exit 0 | 25/35 → 21/30, loại 4 + 5; 51/0/0; `SUCCESS_WITH_REJECTS`; exit 0 (run `20261206-005936-efd30d`) | [Ảnh PowerShell 06/12 00:59] | PASS |
| TC02 | Contract mục 5: dòng sai/trùng bị loại, ghi vị trí và lý do | local | Như TC01; xem `runs/<run_id>/rejected.csv` | 9 dòng loại, đúng vị trí và mã lý do (bảng mục 4) | 9 dòng: SV 23, 24, 25, 26; TT 31, 32, 33, 34, 35 với mã lý do đúng bảng mục 4 | [Ảnh E→T 05/12 13:29 + `rejected.csv`] | PASS |
| TC03 | Contract mục 6: view tổng hợp, SV chưa đóng tiền vẫn có mặt | local | Sau TC01: `SELECT * FROM etl_reporting.v_student_payment_summary WHERE student_id IN ('SV0001','SV0021')` | SV0001: 2 khoản, 9.700.000; SV0021: 0 khoản, 0 | SV0001 `2 | 9700000`; SV0021 `0 | 0`; tên tiếng Việt đúng | [Ảnh 06/12 01:00] | PASS |
| TC04 | Contract mục 8: chạy lại không tạo trùng (idempotent) | local | Chạy lại lệnh TC01 với cùng nguồn | thêm 0 / sửa 0 / giữ 51; đích vẫn 21 SV, 30 TT | 0/0/51 (3 lần liên tiếp); đích `21 | 30` | [Ảnh 06/12 00:59–01:00] | PASS |
| TC05 | Contract mục 8: cập nhật khi dữ liệu nguồn đổi | local | Root: `UPDATE finance_src.payments SET amount_raw='8600000' WHERE source_row_id=1`; chạy CLI; xem view; trả lại `8500000`, chạy lại | 0/1/50; SV0001 9.800.000; sau khi trả lại: 0/1/50, SV0001 9.700.000 | 0/1/50, SV0001 `9800000` (run `20261206-010229-4310b5`); trả lại 0/1/50 (run `20261206-010249-b57da3`) | [Ảnh 06/12 01:02] | PASS |
| TC06 | Bảng phân công E11: thiếu file nguồn thì dừng, không đổi đích | local | `python -m etl run --students data/khong_co.csv`; đếm đích | `FAILED`, `failed_stage = extract`, số Load = null, exit 1; đích không đổi | `FAILED`, `extract`, `FileNotFoundError: Input CSV file not found.`, null, exit 1 (run `20261206-010005-1fa982`); đích vẫn `21 | 30` | [Ảnh 06/12 01:00] | PASS |
| TC07 | Contract mục 6: lỗi ghi trước commit thì rollback toàn bộ | local | Đích rỗng; gọi `load()` với 1 SV hợp lệ + 1 TT trỏ tới `SV9999`; đếm đích | Lỗi khóa ngoại 1452; đích vẫn 0 SV, 0 TT (SV đã ghi cũng bị rollback) | `IntegrityError 1452`; `8.4.13 | 0 | 0` | [Ảnh 05/12 ~15:40] | PASS |

Ghi chú:
- TC07 kiểm ở mức module Load (gọi `load()` trực tiếp). Ở mức CLI, trường hợp Load lỗi được kiểm bằng unit test (`test_load_failure_closes_both_connections_and_hides_secrets`).
- `COMMIT_UNKNOWN` (mất kết nối đúng lúc commit) chỉ được kiểm bằng **mock**; chưa giả lập mất kết nối thật.
- TC03 và TC05 dùng số theo dữ liệu mẫu hiện tại (Dũng chốt 05/12/2026), khác số trong Bảng phân công bản đầu (2.000.000 / 2.100.000).

## 4. Chi tiết 9 dòng bị loại (TC02)

| Nguồn | Dòng (`source_row_id`) | Khóa | Mã lý do |
|---|---:|---|---|
| students | 23 | SV0001 | `DUPLICATE_IDENTICAL` |
| students | 24 | SV0100 | `DUPLICATE_CONFLICT` |
| students | 25 | SV0100 | `DUPLICATE_CONFLICT` |
| students | 26 | SV01 | `INVALID_STUDENT_ID` |
| payments | 31 | P0003 | `DUPLICATE_IDENTICAL` |
| payments | 32 | P0004 | `DUPLICATE_IDENTICAL` |
| payments | 33 | P0031 | `INVALID_DATE` |
| payments | 34 | P0032 | `AMOUNT_OUT_OF_RANGE` |
| payments | 35 | P0033 | `STUDENT_NOT_IN_BATCH` |

## 5. Kiểm thử bổ sung (ngoài TC01–TC07)

| Ca | Môi trường | Kết quả | Trạng thái |
|---|---|---|---|
| Sai mật khẩu nguồn | local (06/12 00:54, tình cờ) | `FAILED`, `extract`, `MySQL error 1045 during extract.`, exit 1, đích không đổi (0/0), không lộ mật khẩu | PASS |
| Sai mật khẩu đích | cloud | `FAILED`, `load`, số E/T giữ, số Load null, đích không đổi | PASS (cloud) |
| MySQL nguồn tắt | cloud | `FAILED`, `extract`, exit 1 | PASS (cloud) |
| Thiếu tham số `--students` | cloud | argparse báo lỗi, exit 2 | PASS (cloud) |
| Thiếu CSV khi MySQL nguồn tắt (sau S1) | cloud (06/12) | `FAILED`, `extract`, `FileNotFoundError: Input CSV file not found.`, exit 1; không mở kết nối nguồn | PASS (cloud) |
| TC06 chạy lại sau S1 | local (06/12 12:03, run `20261206-120326-be6e36`) | `FAILED`, `extract`, `FileNotFoundError`, exit 1 | PASS |
| Tài khoản ghi không xóa được | local (05/12) | `DELETE` → ERROR 1142 | PASS |
| Khóa ngoại chặn TT của SV không tồn tại | local (05/12) | ERROR 1452 | PASS |

## 6. Hạn chế đã biết

1. `COMMIT_UNKNOWN` chưa giả lập mất kết nối thật (chỉ mock).
2. Chưa có cơ chế "chỉ một lô chạy một lúc" (contract mục 7) — các lần chạy phải tuần tự.
3. ~~CLI mở kết nối nguồn trước khi kiểm tra file CSV.~~ Đã sửa ở `3fcf882` (Hải), merge vào develop `af4d143` ngày 06/12/2026.
4. Quy tắc dòng CSV thiếu/thừa cột hiện là dừng cả lô; nhóm chưa chốt có chuyển thành loại từng dòng hay không.
