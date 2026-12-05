# Bàn giao Extract đợt 3

## Trạng thái Git

Các thay đổi đợt 2 đã được đẩy lên `origin/feature/extract` tại `651036f`.
Commit `ffb2a90` trên nhánh `feature/extract` đã gộp `develop` tại `e905696`,
gồm Transform và Load giai đoạn 1. Xung đột `.env.example` đã được giải quyết
bằng cách giữ cả `SOURCE_DB_*` và `TARGET_DB_*`. Hai dòng mật khẩu trong
tệp mẫu để trống.

Lấy mã commit của bản bàn giao bằng `git rev-parse --short HEAD` sau khi
commit. Chỉ đẩy lên `origin/feature/extract`. Dũng review và tích hợp vào
`develop`.

## Kết quả kiểm tra

| Mục | Kết quả |
|---|---|
| H1 | Sau khi gộp `develop`, `python -m pytest -q` và `pytest -q` đều đạt **91 ca** trên Python 3.14.5. |
| H2 | Bộ dữ liệu giả lập có 25 hồ sơ sinh viên. Sau khi nạp seed mới vào MySQL cục bộ, truy vấn xác nhận **35 dòng thanh toán, 33 mã khác nhau**, `P0001` có số tiền 8.500.000 đồng. |
| H3 | Phiên nguồn đặt chế độ chỉ đọc qua `SET SESSION TRANSACTION READ ONLY` và chỉ dùng `SOURCE_DB_*`. Các ca thiếu cấu hình, lỗi kết nối, CSV chỉ có header và dòng sai số cột đều đã được kiểm thử. |
| H4 | [Tài liệu E13](e13_python_script.md) có đủ sáu mục. Bảng đánh giá dùng đúng thứ tự và tên tám tiêu chí của [L15](l15_aws_glue.md). |
| H5 | [Hướng dẫn chạy](extract_setup.md) có cách nạp lại seed mẫu, cấp quyền đọc cho hai định danh host, cấu hình hai nhóm biến và cách chạy Extract rồi Transform. |
| H7 | Lượt `extract-f0777b79f383` trên máy Hải dùng MySQL thật với `session_read_only=1`. Extract đọc **25 sinh viên và 35 thanh toán**. Transform giữ **21 sinh viên, 30 thanh toán** và loại **9 dòng**. |

## Đối chiếu chín dòng loại ở H7

| Nguồn | Dòng | Mã lỗi |
|---|---|---|
| students | 23 | `DUPLICATE_IDENTICAL` |
| students | 24, 25 | `DUPLICATE_CONFLICT` |
| students | 26 | `INVALID_STUDENT_ID` |
| payments | 31, 32 | `DUPLICATE_IDENTICAL` |
| payments | 33 | `INVALID_DATE` |
| payments | 34 | `AMOUNT_OUT_OF_RANGE` |
| payments | 35 | `STUDENT_NOT_IN_BATCH` |

Minh chứng gồm ảnh truy vấn MySQL, ảnh terminal của lượt chạy và
`transform_stats.json` cùng `rejected.csv` trong thư mục lượt chạy cục bộ.
Gửi ảnh cho Dũng khi bàn giao. Với bộ mẫu này, tổng của `SV0001` là
9.700.000 đồng từ `P0001` và `P0002`. `SV0021` không có khoản thanh toán.

## Hạng mục đang chờ

H6 (CLI toàn tuyến, `summary.json` và TC06) chờ `etl/load.py` giai đoạn 2
và xác nhận của Dũng.
