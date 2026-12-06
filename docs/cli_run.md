# Chạy toàn luồng ETL bằng CLI

## Chuẩn bị và chạy

Cài các thư viện trong môi trường ảo. Dựng nguồn giả lập theo [hướng dẫn Extract](extract_setup.md) và dựng schema đích theo [hướng dẫn Load](load_setup.md). Điền đủ hai nhóm SOURCE_DB_* và TARGET_DB_* trong .env cục bộ. Dùng tài khoản đọc nguồn và tài khoản ghi đích riêng. Chạy các lệnh từ thư mục gốc của dự án.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m etl run --students data/students.csv
$LASTEXITCODE
```

Mỗi lần chạy tạo một thư mục mới trong runs/ trước khi đọc nguồn. CLI mở kết nối nguồn, chạy Extract và đóng nguồn. Sau đó CLI chạy Transform và chỉ mở kết nối đích khi cả hai bước trước thành công. Load trả số liệu sau khi xử lý giao dịch. CLI đóng kết nối đích, in kết quả và ghi summary.json bằng UTF-8. Dùng run_id trong kết quả để tra hai tệp JSONL, các CSV của Transform và bản tổng kết của đúng lượt chạy.

## Các trường của summary.json

| Trường | Nội dung |
|---|---|
| run_id | Mã duy nhất của lượt chạy, theo mẫu YYYYMMDD-HHMMSS-hex |
| started_at | Thời điểm bắt đầu theo ISO 8601 có múi giờ địa phương |
| finished_at | Thời điểm kết thúc theo ISO 8601 có múi giờ địa phương |
| status | Trạng thái cuối của lượt chạy |
| extracted_students | Số hồ sơ sinh viên đã đọc |
| extracted_payments | Số khoản thanh toán đã đọc |
| valid_students | Số sinh viên hợp lệ sau Transform |
| valid_payments | Số khoản thanh toán hợp lệ sau Transform |
| rejected_students | Số dòng sinh viên bị loại |
| rejected_payments | Số dòng thanh toán bị loại |
| inserted | Tổng số bản ghi thêm mới đã xác nhận |
| updated | Tổng số bản ghi cập nhật đã xác nhận |
| unchanged | Tổng số bản ghi giữ nguyên đã xác nhận |
| failed_stage | extract, transform hoặc load khi lỗi. Thành công ghi null |
| error_message | Tên lỗi và thông điệp chẩn đoán an toàn. Thành công ghi null |

Số liệu của bước đã hoàn tất được giữ nguyên khi bước sau lỗi. Các bước chưa hoàn tất ghi null. Ba số liệu của Load luôn là null khi lượt chạy thất bại hoặc chưa xác nhận được commit. Thông điệp lỗi dùng nội dung do CLI kiểm soát, gồm tên lỗi và mã lỗi MySQL nếu có.

| Trạng thái | Điều kiện | Mã thoát |
|---|---|---:|
| SUCCESS | Load hoàn tất, không có dòng loại | 0 |
| SUCCESS_WITH_REJECTS | Load hoàn tất, có dòng loại | 0 |
| FAILED | Extract, Transform hoặc Load gặp lỗi | 1 |
| COMMIT_UNKNOWN | Load chưa xác định được giao dịch đã commit hay chưa | 3 |
| Lỗi tham số | argparse từ chối lệnh trước khi tạo lượt chạy | 2 |

Nếu gặp COMMIT_UNKNOWN, lưu run_id rồi truy vấn bảng đích để xác minh giao dịch có hiệu lực hay chưa. Sau khi đối chiếu và xác nhận đích, có thể chạy lại cùng lô vì Load xử lý theo khóa và giữ nguyên bản ghi đã khớp. Trong đợt H6, chạy tuần tự từng lô. CLI chưa dùng khóa để ngăn hai tiến trình chạy đồng thời.

## Nghiệm thu với MySQL

Chỉ dùng cơ sở dữ liệu thử nghiệm chứa dữ liệu giả lập cho các bước xóa đích và thay số tiền nguồn. Lưu mã lượt chạy, kết quả SQL và mã thoát cho mỗi ca. So sánh số dòng và nội dung đích trước và sau TC06. Nếu đổi số tiền nguồn để chạy TC05, trả giá trị gốc về 8.500.000 đồng rồi chạy lại để đồng bộ đích.

| Ca | Kết quả cần đối chiếu | Kết quả MySQL của CLI |
|---|---|---|
| Chuẩn bị | 35 dòng nguồn, đích rỗng 0/0 | Ảnh Workbench xác nhận nguồn 35, đích 0 sinh viên và 0 khoản thanh toán |
| TC01 + TC02 | 25/35 vào, 21/30 hợp lệ, loại 4/5. SUCCESS_WITH_REJECTS, thêm 51, cập nhật 0, giữ 0, mã 0 | Đạt trên MySQL cục bộ, lượt `20261205-215529-eb6951`. Số liệu khớp kỳ vọng, mã thoát 0 |
| TC03 | SV0001 có 2 khoản tổng 9.700.000 đồng, SV0021 có 0 khoản và tổng 0 | Đạt. Kết quả truy vấn view trong Workbench khớp cả hai sinh viên và hiển thị đúng tên tiếng Việt |
| TC04 | Chạy lại cùng nguồn, thêm 0, cập nhật 0, giữ 51, mã 0 | Đạt, lượt `20261205-215729-507a4e`. Thêm 0, cập nhật 0, giữ 51, mã thoát 0 |
| TC06 | CSV không tồn tại, FAILED tại extract, ba số Load null, đích giữ nguyên, mã 1 | Đạt. Lượt `20261205-215830-1630da` ghi `FileNotFoundError`, dừng ở `extract`, ba số Load null và mã thoát 1. Workbench xác nhận đích vẫn có 21 sinh viên và 30 khoản thanh toán |
| TC05 | P0001 đổi thành 8.600.000 đồng, thêm 0, cập nhật 1, giữ 50. Tổng SV0001 là 9.800.000 đồng | Đạt. Lượt `20261205-220054-66b454` xác nhận 0 thêm, 1 cập nhật, 50 giữ nguyên, mã thoát 0. Workbench xác nhận view đích của SV0001 có 2 khoản, tổng 9.800.000 đồng |
| Khôi phục | P0001 trở về 8.500.000 đồng, cập nhật 1, giữ 50. Tổng SV0001 trở về 9.700.000 đồng | Đạt. Lượt `20261205-220253-8473a5` đọc lại P0001 = 8.500.000 đồng, nạp với 0 thêm, 1 cập nhật, 50 giữ nguyên, mã thoát 0. Workbench xác nhận view đích của SV0001 có 2 khoản, tổng 9.700.000 đồng |

TC07 kiểm thử rollback ở module Load. Test CLI kiểm tra việc báo FAILED và bỏ số liệu Load khi Load ném lỗi. Chạy cả hai lệnh kiểm thử sau để đối chiếu kết quả của toàn bộ repo.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\pytest.exe -q
```

Sau khi gộp `develop` tại `4f04efe`, cả hai lệnh đều đạt 119 ca trên
Python 3.14.5, gồm 108 ca có sẵn và 11 ca CLI mới. Các ca CLI dùng kết nối
giả lập. Bảng trên ghi riêng kết quả nghiệm thu CLI với MySQL thật.
