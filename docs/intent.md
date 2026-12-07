# Bước 1 — Ý định (Intent)

## Vấn đề cần giải quyết
- Hồ sơ sinh viên (CSV của phòng đào tạo) và thanh toán học phí (MySQL của phòng tài chính) nằm ở hai nơi, khác định dạng, mã sinh viên và ngày ghi không thống nhất, có dòng sai và dòng trùng.
- Cần một quy trình ETL bằng Python đưa dữ liệu sạch về CSDL tổng hợp để báo cáo tổng tiền đã nộp của từng sinh viên.

## Người dùng / bên liên quan
- Người vận hành lô ETL (chạy lệnh, đọc `summary.json`, `rejected.csv`).
- Người xem báo cáo (truy vấn view `v_student_payment_summary`).
- Người quản lý dữ liệu nguồn (sửa các dòng bị loại theo lý do).

## Phạm vi
| Làm | Không làm |
|---|---|
| Đọc CSV + MySQL, chuẩn hóa mã SV/mã TT/ngày/tiền | Giao diện web |
| Loại dòng sai, trùng; ghi lý do và vị trí | Tự sửa dữ liệu nguồn |
| Nạp upsert vào `etl_reporting`, một giao dịch, không xóa | Lưu lịch sử thay đổi (SCD loại 2) |
| CLI, `summary.json`, kết quả từng bước theo `run_id` | Chạy song song nhiều lô |
| Nghiên cứu so sánh Apache NiFi, AWS Glue | Triển khai thật NiFi, Glue |

## Tiêu chí thành công (đo được)
- [x] 60 bản ghi đầu vào → 21 SV + 30 TT hợp lệ, 9 dòng loại có mã lý do (TC01, TC02)
- [x] Chạy lần 2 cùng dữ liệu: thêm 0, sửa 0, giữ 51 (TC04)
- [x] Đổi số tiền P0001 ở nguồn: chỉ 1 bản ghi được cập nhật (TC05)
- [x] Thiếu nguồn: dừng trước khi ghi đích, mã thoát 1 (TC06)
- [x] Lỗi ghi giữa chừng: rollback toàn bộ (TC07)
- [x] Toàn bộ kiểm thử tự động pass (119 ca)

## Ràng buộc
- Thời hạn: 20h ngày 07/12/2026.
- Công nghệ bắt buộc: Python (3.14.5), MySQL (8.4 LTS).
- Yêu cầu nộp bài: báo cáo điện tử gồm Word và PDF (có thể nén), trình bày theo chuẩn khoa học.

## Cổng duyệt
- [x] Cả nhóm đồng ý phạm vi và tiêu chí thành công
