# Bước 2 — Đặc tả (Spec)

Chi tiết trường, kiểu và mã lỗi nằm trong [data_contract.md](data_contract.md) v1.1 (Approved 06/12/2026).

## Yêu cầu chức năng
| Mã | Yêu cầu | Ưu tiên | Acceptance criteria (kiểm thử được) |
|---|---|---|---|
| R01 | Đọc `data/students.csv` và `finance_src.payments`, giữ giá trị thô và `source_row_id` | Cao | 25 SV, 35 TT; thiếu CSV hoặc sai header thì dừng lô (TC06) |
| R02 | Chuẩn hóa mã SV, mã TT, họ tên, lớp, ngày, số tiền | Cao | ` sv-0001 ` → `SV0001`; `01/09/2026` → `2026-09-01`; `SV01` bị loại |
| R03 | Loại dòng sai và trùng, ghi `rejected.csv` | Cao | 9 dòng loại đúng vị trí và mã lý do (TC02) |
| R04 | Nạp upsert theo khóa vào `etl_reporting` trong một giao dịch, không xóa | Cao | Lần 1: 51/0/0 (TC01); lần 2: 0/0/51 (TC04); đổi P0001: 0/1/50 (TC05) |
| R05 | View tổng hợp có cả SV chưa đóng tiền | Cao | SV0001 = 2 khoản / 9.700.000; SV0021 = 0 / 0 (TC03) |
| R06 | Lỗi ghi trước commit thì rollback | Cao | Lô có TT của SV9999 → lỗi 1452, đích 0/0 (TC07) |
| R07 | CLI ghi `summary.json` và trả mã thoát | Trung bình | 15 trường; mã thoát 0/1/2/3 |

## Business rules
| Mã | Quy tắc |
|---|---|
| BR01 | Mã SV: trim, viết hoa, cho phép một `-` hoặc một khoảng trắng sau tiền tố, phải đúng `SV` + 4 số; không tự thêm số 0. Mã TT tương tự với `P`. |
| BR02 | Ngày chỉ nhận `YYYY-MM-DD` hoặc `DD/MM/YYYY`, phải có thật, năm 1000–9999. |
| BR03 | Số tiền là số nguyên viết liền, 1 … 999.999.999.999. |
| BR04 | Kiểm tra trường trước, lọc trùng sau, kiểm tra tham chiếu cuối. |
| BR05 | Trùng giống hệt: giữ dòng đầu. Trùng mâu thuẫn: loại cả nhóm. |
| BR06 | Thanh toán chỉ hợp lệ khi SV hợp lệ trong cùng lô. |
| BR07 | Load: thêm khóa mới, sửa khi khác, giữ khi giống; không xóa. |

## Phân quyền
| Vai trò | Được làm | Không được làm |
|---|---|---|
| `etl_source_reader` | SELECT `finance_src.payments` (phiên READ ONLY) | Ghi nguồn |
| `etl_target_writer` | SELECT, INSERT, UPDATE `etl_reporting` | DELETE (MySQL báo 1142) |

## Trường hợp biên và ngoại lệ
- Mất kết nối đúng lúc commit → `COMMIT_UNKNOWN`, mã thoát 3, kiểm tra đích trước khi chạy lại.
- Dòng CSV sai số cột → dừng cả lô (hạn chế đã ghi nhận).

## Cổng duyệt
- [x] Mỗi yêu cầu có acceptance criteria
- [x] Không còn câu hỏi mở quan trọng
