# C07 So sánh ba phương án ETL: Python Script, Apache NiFi, AWS Glue

- Bản nháp 0.1, Claude soạn ngày 05/12/2026 để nhóm duyệt. Tổng hợp từ [E13 Python Script](e13_python_script.md) (Hải), [T15 Apache NiFi](t15_apache_nifi.md) (Dũng) và [L15 AWS Glue](l15_aws_glue.md) (Hùng).
- Ba phương án đại diện cho ba cách triển khai mà đề yêu cầu so sánh: **script tự viết**, **công cụ on-premises** (NiFi) và **dịch vụ cloud** (AWS Glue).
- Chỉ Python Script được triển khai và kiểm thử thật (119 test, TC01–TC07, xem [test-report.md](test-report.md)). NiFi và Glue là nghiên cứu lý thuyết theo tài liệu chính thức.

## 1. Bối cảnh so sánh

| Đặc điểm bài toán | Giá trị trong đồ án |
|---|---|
| Nguồn | `data/students.csv` (25 dòng) và MySQL `finance_src.payments` (35 dòng) |
| Đích | MySQL `etl_reporting` (`students`, `payments`, view tổng hợp) |
| Kết quả mong đợi | 21 sinh viên + 30 thanh toán hợp lệ, 9 dòng loại |
| Yêu cầu chính | Chuẩn hóa mã và ngày, xử lý sai/trùng, nhật ký loại, upsert theo khóa, chạy ≥2 lần không trùng |
| Môi trường | Máy cá nhân Windows, Python 3.14, MySQL 8.4 |

## 2. Bảng so sánh tám tiêu chí

| Tiêu chí | Python Script | Apache NiFi (on-premises) | AWS Glue (cloud) |
|---|---|---|---|
| **Chi phí** | Không tốn phí phần mềm. Dùng máy sẵn có. Chi phí là thời gian viết và bảo trì mã | Phần mềm miễn phí (Apache 2.0). Cần máy chạy dịch vụ Java 21 thường trực và công vận hành | Trả theo DPU-giờ (ví dụ 0,44 USD/DPU-giờ, tối thiểu 1 phút) cộng S3, CloudWatch, Secrets Manager, mạng |
| **Cài đặt** | Python, môi trường ảo, 2 thư viện, MySQL. Nhóm đã cài xong trên máy Dũng | Cài Java 21, NiFi, JDBC driver MySQL, cấu hình pool kết nối và từng processor | Không cài máy chủ nhưng phải có tài khoản AWS, IAM Role, S3, Glue Connection, VPC/Security Group |
| **Kỹ năng cần có** | Python, SQL, Git, pytest | Khái niệm NiFi (FlowFile, processor, Controller Service, Expression Language), SQL, thêm script cho quy tắc khó | AWS (IAM, S3, VPC, CloudWatch), Python/PySpark, SQL |
| **Xử lý lỗi / chạy lại** | Tự lập trình: một giao dịch cho hai bảng, rollback, `COMMIT_UNKNOWN`, upsert không trùng. Đã kiểm bằng TC04, TC06, TC07 | Có sẵn `failure`/`retry`, hàng đợi, phát lại từ Provenance. Mỗi bảng là một giao dịch riêng. Upsert MySQL cần chạy thử để xác nhận | Có thử lại (`MaxRetries`), Job Bookmarks, Workflows. Upsert và giao dịch nhiều bảng vẫn phải tự viết trong Job |
| **Lập lịch** | Nhờ Windows Task Scheduler hoặc cron | Có sẵn trong processor: Timer driven hoặc CRON driven | Glue Triggers (cron, theo điều kiện) hoặc EventBridge theo sự kiện |
| **Giám sát** | `summary.json`, `rejected.csv` theo từng `run_id`, mã thoát 0/1/3 | Giao diện thời gian thực, bulletin lỗi, Data Provenance từng bản ghi | CloudWatch Logs/Metrics, cảnh báo qua SNS, Spark UI |
| **Khối lượng dữ liệu phù hợp** | Lô nhỏ đến vừa, chạy trên một máy | Nhỏ đến lớn, nhiều nguồn, luồng liên tục. Có cluster | Vừa đến rất lớn (GB–TB) với Spark phân tán |
| **Bảo mật thông tin đăng nhập** | `.env` cục bộ không commit, tài khoản quyền tối thiểu (`etl_source_reader` chỉ đọc, `etl_target_writer` không DELETE) | Parameter Context sensitive, mã hóa bằng sensitive props key, giao diện HTTPS có đăng nhập. Vẫn dùng hai tài khoản quyền tối thiểu | Secrets Manager (xoay vòng mật khẩu), IAM Role, KMS, TLS trong VPC |

## 3. Mức độ đáp ứng yêu cầu riêng của đồ án

Ký hiệu: **Có sẵn** = công cụ làm được bằng cấu hình. **Tự viết** = phải viết mã hoặc script. **Đã kiểm** = nhóm đã chạy thử có minh chứng.

| Yêu cầu | Python Script | Apache NiFi | AWS Glue |
|---|---|---|---|
| Đọc CSV + MySQL khác định dạng | Đã kiểm (25/35) | Có sẵn (`GetFile`, `QueryDatabaseTableRecord`) | Có sẵn (S3, JDBC, Crawler) |
| Chuẩn hóa mã SV, ngày, số tiền | Đã kiểm | Có sẵn (`UpdateRecord`) | Tự viết trong Job |
| Phân biệt trùng giống / trùng mâu thuẫn | Đã kiểm (dòng 23–25, 31–32) | Tự viết (script) | Tự viết trong Job |
| Nhật ký loại có lý do và vị trí nguồn | Đã kiểm (9 dòng) | Có sẵn một phần (luồng `failure` → `PutFile`) | Tự viết, ghi ra S3 |
| Upsert theo khóa, chạy 2 lần không trùng | Đã kiểm (TC01 51/0/0, TC04 0/0/51) | Có sẵn (`PutDatabaseRecord` UPSERT), cần chạy thử với MySQL | Tự viết trong Job |
| Ghi hai bảng trong một giao dịch | Đã kiểm (TC07 rollback) | Không có sẵn (mỗi processor một giao dịch) | Tự viết trong Job |
| Đếm insert / update / unchanged | Đã kiểm | Tự viết | Tự viết |

## 4. Kết luận và lựa chọn của nhóm

1. **Nhóm chọn Python Script** cho đồ án. Dữ liệu nhỏ (60 bản ghi), chạy trên máy cá nhân, và các quy tắc quan trọng nhất (trùng mâu thuẫn, một giao dịch cho hai bảng, đếm insert/update/unchanged) đều phải tự viết ở cả hai công cụ còn lại. Script cho phép kiểm thử tự động (119 test) và review qua Git.
2. **Apache NiFi** hợp lý khi tổ chức có nhiều nguồn dữ liệu sinh viên, cần luồng chạy liên tục, cần người vận hành theo dõi trực quan và muốn giữ dữ liệu tại chỗ.
3. **AWS Glue** hợp lý khi dữ liệu đã nằm trên AWS, khối lượng lớn hoặc tăng nhanh, và tổ chức muốn dịch vụ được quản lý thay vì tự vận hành máy chủ.

Nhận xét chung: công cụ càng "có sẵn" thì phần hạ tầng càng dễ, nhưng **quy tắc nghiệp vụ** vẫn phải do nhóm thiết kế và kiểm thử. Vì vậy data contract và bộ test case vẫn dùng được nếu sau này đổi sang NiFi hoặc Glue.

## 5. Nguồn

Xem mục Nguồn tham khảo trong E13, T15 và L15. Giá AWS Glue lấy theo L15 (tra 05/12/2026, có thể thay đổi theo vùng).
