# E13 Phương án triển khai ETL bằng Python Script

## 1. Cách hoạt động

ETL gồm ba bước. Extract đọc bản ghi từ nguồn và giữ thông tin truy vết. Transform kiểm tra, chuẩn hóa và chia các bản ghi theo kết quả xử lý. Load đưa dữ liệu hợp lệ vào đích theo khóa định danh, rồi xác nhận kết quả ghi. Với Python Script, các bước này do nhóm định nghĩa bằng mã nguồn, cấu hình và lệnh chạy.

Một lô có thể chạy thủ công trong môi trường ảo Python hoặc được hệ điều hành kích hoạt theo lịch bằng Windows Task Scheduler hay cron. Khi lên lịch, cần chỉ định đúng thư mục làm việc, chương trình Python của môi trường ảo và nơi ghi nhật ký. Phải tránh chạy chồng hai lô ghi cùng bảng đích. Tác vụ định kỳ cũng cần quy định số lần thử lại và điều kiện dừng để tránh lặp lỗi dữ liệu hay lỗi cấu hình.

## 2. Áp dụng vào ETL Student Integration

```mermaid
flowchart LR
    A["CSV sinh viên"] --> C["Extract"]
    B["MySQL nguồn"] --> C
    C --> D["Transform"]
    D --> E["Load"]
```

Extract đọc 25 hồ sơ CSV và 35 dòng thanh toán MySQL. Module dùng thư viện chuẩn `csv`, `json` và `pathlib` để đọc hoặc ghi tệp, `mysql-connector-python` để kết nối MySQL và `python-dotenv` để đọc cấu hình cục bộ. Hai tệp JSONL giữ giá trị thô và `source_row_id`. Giá trị này là số dòng vật lý của CSV hoặc ID của dòng MySQL.

Transform chuẩn hóa mã, ngày và số tiền, xử lý trùng khóa rồi đối chiếu khoản thanh toán với sinh viên hợp lệ trong cùng lô. Với bộ mẫu đợt 2, kỳ vọng có 21 sinh viên hợp lệ, 30 khoản thanh toán hợp lệ và 9 dòng loại. Tệp `rejected.csv` giữ lý do loại và vị trí nguồn. Nhóm dùng pytest để kiểm thử quy tắc và trường hợp biên.

Load nhận bản ghi hợp lệ để ghi MySQL đích `etl_reporting`. Chính sách dự kiến là thêm khóa mới, cập nhật giá trị thay đổi và giữ nguyên bản ghi đã khớp. Khi ghi hai bảng, xác nhận giao dịch trước khi ghi nhận số lượng đã nạp. CLI điều phối toàn bộ lô và ca TC06 được triển khai ở H6 sau khi nhóm chốt giao diện.

## 3. Ưu điểm và nhược điểm

**Chi phí và triển khai.** Có thể tận dụng máy đang cài Python và MySQL nên lô mẫu chạy cục bộ mà không cần mua dịch vụ ETL. Chi phí vẫn gồm thời gian cài đặt, bảo trì, chạy kiểm thử và lưu nhật ký. Ghim phiên bản thư viện giúp các thành viên tái tạo môi trường.

**Tính linh hoạt và kiểm thử.** Các quy tắc như nhận hai định dạng ngày, phân biệt trùng giống và trùng mâu thuẫn, hoặc từ chối thanh toán thiếu sinh viên có thể diễn đạt trực tiếp trong mã. Nhóm review được thay đổi qua Git và có thể dùng mock để kiểm tra nhánh lỗi rồi chạy riêng một lượt với MySQL thật.

**Giám sát và vận hành.** Tệp theo lượt chạy phù hợp với bài tập, nhưng cảnh báo, lưu giữ nhật ký và theo dõi nhiều lô cần được xây dựng thêm. Người bảo trì phải điều tra lỗi kết nối, dữ liệu, khóa hoặc giao dịch và quyết định cách chạy lại. Thông tin đăng nhập được tách khỏi mã nguồn. Tài khoản Extract có quyền đọc, còn tài khoản Load được cấp quyền riêng phù hợp bảng đích.

**Mở rộng.** Với 60 bản ghi mẫu, đọc một lô trong bộ nhớ đơn giản và dễ kiểm tra. Khi dữ liệu lớn hơn, cần đánh giá bộ nhớ, phân trang hoặc đọc theo lô, khóa bảng, thời gian giao dịch và khả năng chạy song song. Chỉ tăng mức độ phức tạp sau khi đo đạc và xác định nút thắt.

## 4. Bảng tiêu chí đánh giá chung

| Tiêu chí | Python Script | Apache NiFi | AWS Glue |
|---|---|---|---|
| Chi phí | Tận dụng máy cục bộ. Nhóm chịu thời gian vận hành | Cần hạ tầng chạy NiFi và công sức cấu hình, vận hành | Chi phí phụ thuộc tài nguyên AWS sử dụng |
| Cài đặt | Python, môi trường ảo, trình kết nối và MySQL | Cài máy chủ NiFi, cấu hình processor và kết nối | Cấu hình tài khoản AWS, kết nối, quyền và job |
| Kỹ năng cần có | Python, SQL, Git và kiểm thử | Thiết kế luồng, processor và vận hành NiFi | Job ETL, AWS IAM, mạng và theo dõi dịch vụ |
| Xử lý lỗi / chạy lại | Tự lập trình phân loại lỗi, xác định lô và bảo toàn giao dịch | Có quan hệ xử lý lỗi, hàng đợi và lịch sử FlowFile. Quy tắc cần cấu hình | Có thể giám sát lần chạy và tổ chức lại job. Quy tắc cập nhật đích vẫn cần thiết kế |
| Lập lịch | Hệ điều hành hoặc công cụ điều phối riêng | Lập lịch cho processor hoặc luồng theo cấu hình | Có thể dùng cơ chế lập lịch, kích hoạt job của AWS |
| Giám sát | Log và báo cáo lô do nhóm xây dựng | Giao diện luồng và thông tin truy vết FlowFile | Nhật ký, trạng thái job và công cụ giám sát AWS |
| Khối lượng dữ liệu phù hợp | Lô nhỏ, quy tắc riêng, dễ kiểm tra tại chỗ | Nhiều nguồn và luồng cần quan sát trực quan | Pipeline trên AWS cần dịch vụ quản lý hạ tầng chạy job |
| Bảo mật thông tin đăng nhập | Biến cục bộ, tài khoản riêng theo quyền tối thiểu | Cấu hình tham số nhạy cảm và kiểm soát truy cập | Phân quyền IAM và cấu hình thông tin kết nối theo dịch vụ |

Bảng dùng cùng tám tiêu chí và thứ tự với [tài liệu L15 của Hùng](l15_aws_glue.md) để nhóm tổng hợp so sánh C07. Số liệu 25/35 và 21/30/9 là chỉ số chức năng của bộ mẫu.

## 5. Kết luận

Chọn Python Script cho đồ án vì dữ liệu ở CSV và MySQL cục bộ, khối lượng nhỏ và quy tắc nghiệp vụ cần đọc, kiểm thử và giải thích trực tiếp. Cân nhắc NiFi nếu nhóm có nhiều luồng tích hợp cần theo dõi trực quan. Cân nhắc AWS Glue nếu dữ liệu và vận hành tập trung trên AWS và nhóm cần hạ tầng chạy job được quản lý.

## 6. Nguồn tham khảo

- [Python CSV](https://docs.python.org/3/library/csv.html) và [Python JSON](https://docs.python.org/3/library/json.html).
- [MySQL Connector/Python Developer Guide](https://dev.mysql.com/doc/connector-python/en/).
- [Apache NiFi User Guide](https://nifi.apache.org/nifi-docs/user-guide.html).
- [AWS Glue Developer Guide](https://docs.aws.amazon.com/glue/latest/dg/what-is-glue.html).
