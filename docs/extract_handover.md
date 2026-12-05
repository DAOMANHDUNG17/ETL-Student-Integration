# Bàn giao Extract đợt 2

## Trạng thái Git

Nhánh bàn giao là `feature/extract`. Bản `origin/feature/extract` gần nhất
được xác nhận trong bản clone là `24f17bf`. Các thay đổi H1–H5 dựa trên bản
`origin/develop` lưu tại máy, `d100588`. Việc đẩy cập nhật cần được xác nhận
trên GitHub. Lấy mã commit của bản đang bàn giao bằng `git rev-parse --short HEAD`
sau khi nhận nhánh. Dũng phụ trách tích hợp vào `develop`.

## Công việc đã kiểm chứng

| Mục | Thay đổi và kết quả |
|---|---|
| H1 | Dùng `etl/__init__.py` và `pytest.ini` từ Develop. Sau lần merge kiểm tra không xung đột, bộ test gốc đạt 83 ca. Sau phần test mới, cả `python -m pytest -q` và `pytest -q` đạt 91 ca. |
| H2 | Đã đưa nguyên hai tệp dữ liệu giả lập từ gói giao việc vào `data/students.csv` và `sql/seed_source.sql`. Script kiểm tra phân bổ báo 25 hồ sơ, 35 khoản, 33 mã thanh toán và 9 dòng loại. |
| H3 | Kết nối nguồn đặt chế độ phiên chỉ đọc. Thêm 8 ca kiểm tra cấu hình, kết nối, dọn tài nguyên và biên CSV. Dòng thiếu hoặc thừa cột vẫn dừng lô và báo phải có đúng 3 cột. |
| H4 | [Tài liệu E13](e13_python_script.md) giải thích script Python, cách dự án áp dụng và các tiêu chí so với NiFi, AWS Glue. |
| H5 | [Hướng dẫn chạy](extract_setup.md) có tài khoản đọc cho cả hai host, cách thay dữ liệu thử nghiệm, hai lệnh pytest và cách kiểm tra Transform. |

## Kết quả với bộ dữ liệu đợt 2

Đã nạp seed vào SQLite trong bộ nhớ để kiểm tra tập lệnh và dữ liệu. Số đếm
là 35 dòng thanh toán, 33 mã khác nhau. Module Extract chạy qua lớp kết nối
kiểm thử và đọc 25 hồ sơ, 35 khoản. CLI Transform thật chạy trên hai tệp JSONL
đó cho kết quả 21 sinh viên và 30 khoản hợp lệ, loại 9 dòng, gồm 4 dòng sinh
viên và 5 dòng thanh toán. Lượt kiểm tra này dùng SQLite để dựng dữ liệu đầu vào.

Cần nạp lại nguồn MySQL cục bộ và chạy Extract với MySQL thật để chụp bằng chứng
mới. Lượt MySQL thật trước đó `extract-5ce3f54a68a3` dùng bộ mẫu đợt 1.
Khi chuyển sang bộ mẫu đợt 2, tổng của `SV0001` là 9.700.000 đồng
(`P0001` = 8.500.000 và `P0002` = 1.200.000). Dũng và người phụ trách Load
cần dùng giá trị của đúng bộ mẫu khi chạy ca kiểm tra tổng tiền. `SV0021`
vẫn không có khoản thanh toán.

## Việc còn lại

- Nạp lại bảng thử nghiệm trong MySQL, chạy Extract rồi Transform theo hướng dẫn và chụp kết quả.
- Xác nhận mã commit đã được push lên `feature/extract` và gửi minh chứng cho Dũng.
- H6 gồm CLI toàn tuyến và TC06 sẽ làm khi Dũng giao tiếp.
