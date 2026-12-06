# Nghiên cứu công cụ ETL: AWS Glue (L15)

> **Phụ trách:** Hùng (Module Load) · **Hạng mục:** L15 / G3 (Nghiên cứu đề xuất, chuẩn bị cho bảng so sánh C07 giữa Python Script / Apache NiFi / AWS Glue)
> **Phạm vi:** Tài liệu nghiên cứu lý thuyết theo tài liệu chính thức của AWS (không tạo tài khoản AWS hay triển khai thực tế).

---

## 1. AWS Glue là gì và hoạt động như thế nào?

**AWS Glue** là dịch vụ tích hợp dữ liệu và ETL **không máy chủ (serverless)** được quản lý hoàn toàn bởi Amazon Web Services (AWS). Thay vì phải tự thuê máy chủ, cài đặt cụm xử lý (như Apache Spark) và vận hành hạ tầng, người dùng chỉ cần khai báo nguồn dữ liệu, viết hoặc thiết kế trực quan logic chuyển đổi, rồi để AWS Glue tự động cấp phát tài nguyên, chạy tác vụ và giải phóng tài nguyên sau khi hoàn thành.

### Các thành phần cốt lõi trong AWS Glue

1. **AWS Glue Crawler (Trình thu thập lược đồ):**
   - Tự động kết nối tới các kho dữ liệu (Amazon S3, Amazon RDS/MySQL, PostgreSQL, JDBC, DynamoDB...) để quét cấu trúc, kiểu dữ liệu, định dạng file (CSV, JSON, Parquet...) và phân vùng (partition).
   - Dùng bộ phân loại có sẵn (built-in classifiers) hoặc tùy biến để suy luận schema rồi tự động tạo/cập nhật định nghĩa bảng vào Data Catalog.
2. **AWS Glue Data Catalog (Danh mục siêu dữ liệu):**
   - Là kho lưu trữ siêu dữ liệu (metadata repository) trung tâm, tương thích với Apache Hive Metastore.
   - Lưu giữ thông tin database, bảng, tên cột, kiểu dữ liệu, đường dẫn vật lý tới dữ liệu và lịch sử phiên bản schema. Các dịch vụ khác như AWS Glue Job, Amazon Athena, Amazon Redshift Spectrum có thể dùng trực tiếp metadata này.
3. **AWS Glue Job (Tác vụ ETL):**
   - Là thành phần thực thi logic **Extract – Transform – Load**.
   - Hỗ trợ nhiều kiểu thực thi:
     - **Apache Spark / PySpark / Scala:** xử lý phân tán dữ liệu lớn (từ vài GB tới hàng TB).
     - **Python Shell:** chạy script Python nhẹ cho các lô dữ liệu nhỏ hoặc tác vụ điều phối, dùng tài nguyên nhỏ hơn Spark nhiều lần.
     - **Ray:** xử lý song song bằng Python cho tác vụ tính toán chuyên sâu. *(Lưu ý: AWS đã ngừng nhận khách hàng mới cho AWS Glue for Ray từ **30/04/2026**; khách hàng đang sử dụng trước đó vẫn tiếp tục dùng được nhưng không có tính năng mới — xem [AWS Glue for Ray availability change](https://docs.aws.amazon.com/glue/latest/dg/awsglue-ray-jobs-availability-change.html).)*
   - Có thể xây dựng job bằng giao diện kéo-thả **AWS Glue Studio**, Jupyter Notebook tương tác hoặc viết mã script tùy chỉnh.
4. **AWS Glue Trigger & Workflows (Trình kích hoạt và luồng công việc):**
   - **Trigger** dùng để tự động khởi chạy Crawler hoặc Job theo 3 cơ chế:
     - *Scheduled (Lập lịch):* chạy định kỳ bằng biểu thức `cron`.
     - *Conditional (Điều kiện):* chạy nối tiếp khi một Crawler/Job trước đó kết thúc (thành công hoặc thất bại).
     - *On-demand (Thủ công):* kích hoạt theo yêu cầu qua Console/CLI/API.
   - **Workflow** gom nhiều Crawler, Job và Trigger thành một đồ thị luồng (DAG) có thể theo dõi trạng thái tập trung.
5. **AWS Glue Connections & Job Bookmarks (bổ trợ quan trọng):**
   - **Connection:** lưu thông số kết nối mạng/JDBC (URL, VPC, Subnet, Security Group) và tham chiếu thông tin đăng nhập từ **AWS Secrets Manager**.
   - **Job Bookmarks:** ghi nhận trạng thái dữ liệu đã xử lý giữa các lần chạy để hỗ trợ đọc tăng dần (incremental load), tránh xử lý lặp lại file cũ.

### Cơ chế hoạt động tổng quát

1. Khai báo **Connection** kết nối nguồn và đích (S3, RDS/MySQL) cùng quyền **IAM Role**.
2. **Crawler** quét nguồn dữ liệu và ghi định nghĩa bảng vào **Data Catalog**.
3. **Trigger** kích hoạt **ETL Job** đọc dữ liệu dựa trên Data Catalog (hoặc trực tiếp qua JDBC/S3), thực hiện làm sạch, chuẩn hóa, lọc trùng và kiểm tra toàn vẹn.
4. Job ghi kết quả sạch vào kho đích, ghi log loại ra S3 và đẩy log vận hành + chỉ số về **Amazon CloudWatch**.

---

## 2. Thiết kế luồng nếu triển khai dự án *ETL Student Integration* bằng AWS Glue

Nếu chuyển toàn bộ bài toán đồng bộ sinh viên (`data/students.csv`) và thanh toán (`finance_src.payments`) sang hệ sinh thái AWS Glue, kiến trúc sẽ có dạng sau:

```mermaid
flowchart LR
    S3In["Amazon S3 (Raw)<br/>students.csv"] --> Crawler["AWS Glue Crawler"]
    SrcDB["Amazon RDS / MySQL<br/>finance_src.payments"] --> Crawler
    Crawler --> Catalog["AWS Glue Data Catalog<br/>(metadata bảng nguồn)"]

    Secrets["AWS Secrets Manager<br/>(user đọc nguồn & ghi đích)"] -.-> Job
    Catalog --> Job["AWS Glue ETL Job<br/>(Python Shell / PySpark)"]
    S3In --> Job
    SrcDB -- "JDBC (read-only)" --> Job

    Job -- "Upsert 1 transaction:<br/>students -> payments" --> DstDB["Amazon RDS / MySQL<br/>etl_reporting + View"]
    Job -- "rejected.csv &<br/>summary.json" --> S3Out["Amazon S3 (Runs/Logs)"]
    Job --> CW["Amazon CloudWatch<br/>(Logs & Metrics)"]
    Trig["AWS Glue Trigger /<br/>EventBridge (Cron)"] -.-> Job
```

### Chi tiết từng bước trong luồng Glue

1. **Nguồn dữ liệu (Extract):**
   - Tệp `students.csv` được tải lên một bucket **Amazon S3** (ví dụ `s3://etl-student-raw/students/students.csv`).
   - Bảng `finance_src.payments` nằm trên **Amazon RDS for MySQL** (hoặc MySQL nội bộ kết nối qua VPC/VPN), được kết nối thông qua **AWS Glue JDBC Connection** với tài khoản chỉ đọc `etl_source_reader` lưu trong **AWS Secrets Manager**.
   - Lưu ý: nếu nguồn CSV cần giữ đúng `source_row_id` từ dòng 2 và không suy đoán nhầm kiểu cột (ví dụ giữ nguyên chuỗi thô `' sv-0001 '`, `'31/02/2026'`), Crawler/Job phải cấu hình đọc toàn bộ cột ở dạng `string` để tránh tự động ép kiểu sớm.
2. **Chuẩn hóa và kiểm tra nghiệp vụ (Transform):**
   - Với khối lượng nhỏ của đề tài (60 dòng mẫu, hoặc dưới vài trăm nghìn dòng), chọn **AWS Glue Python Shell Job** (chọn **0.0625 DPU (mặc định) hoặc 1 DPU**, tính tiền tối thiểu 1 phút) là tối ưu nhất vì tái sử dụng gần như nguyên vẹn logic chuẩn hóa Python hiện có (`normalize_student_id`, `parse_date`, `parse_amount`, lọc trùng `DUPLICATE_IDENTICAL` / `DUPLICATE_CONFLICT`, kiểm tra `STUDENT_NOT_IN_BATCH`), không chịu chi phí khởi động cụm Spark.
   - Nếu dữ liệu phình lên hàng chục triệu bản ghi, chuyển sang **AWS Glue Spark (PySpark)** dùng `DynamicFrame`/`DataFrame` để xử lý song song, gom nhóm theo khóa trên cụm phân tán.
   - Các bản ghi bị loại (`rejected.csv`) và thống kê chạy (`summary.json`) được ghi ra S3 theo tiền tố `s3://etl-student-logs/runs/<run_id>/`.
3. **Nạp vào CSDL đích (Load):**
   - Job mở kết nối đích riêng bằng **Glue Connection** trỏ tới `etl_reporting` dùng tài khoản `etl_target_writer` (chỉ có `SELECT, INSERT, UPDATE`, lưu mật khẩu trong **AWS Secrets Manager**).
   - **Điểm cần lưu ý kỹ thuật:** Spark JDBC writer mặc định của AWS Glue chỉ hỗ trợ `append` hoặc `overwrite`, **không tự động hỗ trợ upsert có đếm `inserted / updated / unchanged` trong 1 transaction 2 bảng có khóa ngoại**. Do đó, để giữ đúng hợp đồng dữ liệu mục 6 (nạp `students` trước `payments`, không xóa, đếm chính xác 3 chỉ số, rollback khi lỗi), cần:
     - Với Python Shell: dùng trực tiếp `mysql-connector-python` hoặc `PyMySQL` quản lý transaction tường minh (`BEGIN ... COMMIT / ROLLBACK`).
     - Với Spark: ghi vào bảng tạm (staging table) rồi thực thi câu lệnh SQL `INSERT ... ON DUPLICATE KEY UPDATE` / `MERGE` trong 1 transaction.
4. **Lập lịch và giám sát:**
   - Gắn **Glue Trigger** (cron) hoặc **Amazon EventBridge** (kích hoạt ngay khi có file `students.csv` mới tải lên S3).
   - Toàn bộ stdout/stderr, thời gian chạy và cảnh báo lỗi gửi tự động về **Amazon CloudWatch** và có thể kết nối **Amazon SNS** gửi email khi job `FAILED`.

---

## 3. Ưu điểm và nhược điểm của AWS Glue

### Ưu điểm
- **Không cần quản trị hạ tầng (Serverless):** Không phải cài đặt, vá lỗi hay vận hành server/cluster Spark; tự động co giãn tài nguyên (Auto Scaling) theo tải.
- **Tích hợp sâu với hệ sinh thái AWS:** Kết nối tự nhiên với S3, RDS, Redshift, Athena, IAM, Secrets Manager, CloudWatch, EventBridge và Step Functions.
- **Quản lý siêu dữ liệu tập trung:** Crawler + Data Catalog giúp phát hiện schema tự động và chia sẻ metadata giữa nhiều dịch vụ phân tích.
- **Khả năng mở rộng cao:** Dễ dàng xử lý từ lô dữ liệu nhỏ (Python Shell) đến dữ liệu lớn nhiều GB–TB (Apache Spark phân tán).
- **Bảo mật cấp doanh nghiệp:** Tách quyền chi tiết qua IAM Role, mã hóa dữ liệu lúc nghỉ (KMS) và trên đường truyền (TLS/SSL), không cần lưu mật khẩu trong code hay file `.env`.

### Nhược điểm
- **Phụ thuộc nền tảng (Vendor Lock-in):** Gắn chặt với hệ sinh thái AWS (Data Catalog, DynamicFrame, IAM, VPC); khó mang nguyên xi sang chạy local hoặc cloud khác.
- **Chi phí không kinh tế với dữ liệu rất nhỏ:** Dù tính tiền theo giây (tối thiểu 1 phút), vẫn tốn phí DPU cho Job, phí Crawler, S3, NAT Gateway (nếu RDS nằm trong private subnet) và Secrets Manager — quá thừa so với một script Python chạy cục bộ miễn phí trên 60–10.000 dòng.
- **Độ trễ khởi động (Cold start) và khó debug cục bộ:** Spark job có thời gian khởi động cụm (vài chục giây đến hơn 1 phút); việc phát triển và kiểm thử đơn vị (unit test) phức tạp hơn Python thuần, cần Docker image của AWS Glue hoặc Interactive Sessions.
- **Hạn chế khi thao tác giao dịch OLTP/Upsert phức tạp:** Spark JDBC mặc định không mạnh về upsert có đối chiếu từng dòng và rollback nhiều bảng trong một transaction MySQL; vẫn phải viết thêm logic SQL/Python thủ công.
- **Cấu hình mạng phức tạp:** Để Glue kết nối được vào MySQL trong VPC riêng cần thiết lập Subnet, Security Group (self-referencing rule), Route Table, VPC Endpoint cho S3/Secrets Manager.

---

## 4. Bảng tiêu chí đánh giá chung (AWS Glue)

> Bảng này sử dụng đúng 8 tiêu chí thống nhất của nhóm để phục vụ tổng hợp so sánh **C07** cùng **Python Script (Hải)** và **Apache NiFi (Dũng)**.

| Tiêu chí | Đánh giá đối với AWS Glue |
| --- | --- |
| **Chi phí** | Trả tiền theo mức dùng thực tế (**pay-as-you-go**) theo đơn vị DPU-giờ: khoảng `$0.44 / DPU-giờ` (ví dụ trên trang giá AWS, giá thay đổi theo vùng; tra cứu ngày 05/12/2026), tính theo giây, tối thiểu 1 phút. Python Shell chọn **0.0625 DPU (mặc định) hoặc 1 DPU**, tính tiền tối thiểu 1 phút; Spark tối thiểu `2 DPU` (mặc định `10 DPU`). Ngoài ra còn phát sinh chi phí phụ trợ (Crawler, S3, CloudWatch, Secrets Manager, NAT/VPC Endpoint nếu dùng private RDS). Không phù hợp về chi phí cho bài toán học tập/nhỏ chạy cục bộ. |
| **Cài đặt** | Không cần cài phần mềm hay dựng server vật lý (serverless trên AWS Console/IaC như Terraform/CloudFormation). Tuy nhiên cần có tài khoản AWS, cấu hình IAM Role, S3 bucket, Glue Connection và hạ tầng mạng VPC/Security Group để kết nối RDS/MySQL — bước thiết lập ban đầu phức tạp hơn chạy script local. |
| **Kỹ năng cần có** | Cần kiến thức điện toán đám mây AWS (IAM, S3, VPC, Secrets Manager, CloudWatch), SQL và Python/PySpark (hoặc sử dụng giao diện kéo-thả AWS Glue Studio cho các luồng cơ bản). Đường cong học tập cao hơn Python Script thuần. |
| **Xử lý lỗi / chạy lại** | Hỗ trợ tự động thử lại theo cấu hình (`MaxRetries`), theo dõi tiến độ tăng dần bằng **Job Bookmarks** (tránh đọc lại file S3 đã xử lý), và điều phối luồng rẽ nhánh lỗi bằng Glue Workflows hoặc AWS Step Functions. Tuy nhiên tính idempotent (upsert không tạo trùng) và rollback 1 transaction trên nhiều bảng MySQL vẫn phải tự lập trình trong Job. |
| **Lập lịch** | Tích hợp sẵn **AWS Glue Triggers** hỗ trợ biểu thức `cron`, chạy theo chuỗi điều kiện (conditional trigger sau khi Crawler/Job trước hoàn tất), hoặc kết hợp **Amazon EventBridge** để kích hoạt theo sự kiện (ví dụ vừa có file CSV mới lên S3). |
| **Giám sát** | Tích hợp sẵn với **Amazon CloudWatch** (lưu log chi tiết driver/executor, theo dõi CPU/RAM/DPU, thời gian chạy, cảnh báo Alarm qua SNS) và giao diện **AWS Glue Job Run Monitoring / Spark UI** để phân tích nút thắt hiệu năng. |
| **Khối lượng dữ liệu phù hợp** | Tối ưu cho dữ liệu **trung bình đến rất lớn** (từ hàng trăm MB, hàng GB đến nhiều TB) với Spark phân tán; có thể chạy dữ liệu nhỏ bằng Python Shell nhưng vẫn dư thừa hạ tầng nếu dữ liệu chỉ vài chục tới vài chục nghìn dòng. |
| **Bảo mật thông tin đăng nhập** | Mức độ cao: lưu mật khẩu CSDL tập trung trong **AWS Secrets Manager** (hỗ trợ xoay vòng mật khẩu tự động), phân quyền tối thiểu qua **AWS IAM Role** (tách riêng quyền đọc nguồn và ghi đích), mã hóa dữ liệu bằng **AWS KMS** và truyền tải qua TLS trong mạng nội bộ VPC — không lưu mật khẩu trong mã nguồn hay file cấu hình. |

---

## 5. Kết luận: Khi nào nên chọn AWS Glue?

### Nên chọn AWS Glue khi:
- Dữ liệu của hệ thống đã hoặc sẽ đặt trên **AWS** (S3 Data Lake, Amazon RDS, Amazon Redshift, Athena).
- Khối lượng dữ liệu **lớn hoặc tăng trưởng nhanh** (nhiều GB–TB/ngày), cần sức mạnh xử lý phân tán của Spark và tự động co giãn tài nguyên mà không muốn duy trì đội ngũ vận hành hạ tầng server.
- Doanh nghiệp cần **lập lịch tự động, giám sát tập trung (CloudWatch), quản trị metadata (Data Catalog)** và chuẩn bảo mật cao (IAM, Secrets Manager, KMS).
- Muốn xây dựng nhiều pipeline dữ liệu đồng bộ liên phòng ban, có khả năng mở rộng lâu dài.

### Không nên chọn AWS Glue khi:
- Bài toán có **quy mô nhỏ** (như đề tài hiện tại: 60 dòng mẫu hoặc dữ liệu vài nghìn dòng chạy cục bộ trên máy cá nhân / một máy chủ MySQL đơn lẻ) — **Python Script** đơn giản, miễn phí, dễ kiểm thử unit test và dễ kiểm soát transaction hơn nhiều.
- Yêu cầu xử lý luồng thời gian thực cực thấp (mili-giây) hoặc cần định tuyến dữ liệu linh hoạt tại chỗ (on-premises) giữa nhiều hệ thống nội bộ — lúc đó **Apache NiFi** hoặc công cụ streaming chuyên dụng sẽ phù hợp hơn.
- Tổ chức không dùng AWS hoặc bị ràng buộc không được đưa dữ liệu nhạy cảm lên đám mây công cộng.

---

## 6. Nguồn tham khảo

1. AWS Glue Documentation — *What is AWS Glue?*: https://docs.aws.amazon.com/glue/latest/dg/what-is-glue.html
2. AWS Glue Documentation — *Defining crawlers in AWS Glue*: https://docs.aws.amazon.com/glue/latest/dg/add-crawler.html
3. AWS Glue Documentation — *Populating the AWS Glue Data Catalog*: https://docs.aws.amazon.com/glue/latest/dg/populate-data-catalog.html
4. AWS Glue Documentation — *Authoring jobs in AWS Glue* (Spark & Python Shell): https://docs.aws.amazon.com/glue/latest/dg/author-job.html
5. AWS Glue Documentation — *Tracking processed data using job bookmarks*: https://docs.aws.amazon.com/glue/latest/dg/monitor-continuations.html
6. AWS Glue Documentation — *Triggering jobs in AWS Glue*: https://docs.aws.amazon.com/glue/latest/dg/trigger-jobs.html
7. AWS Glue Documentation — *Security in AWS Glue* (IAM, Secrets Manager, Encryption): https://docs.aws.amazon.com/glue/latest/dg/security.html
8. AWS Glue Official Pricing — *AWS Glue Pricing*: https://aws.amazon.com/glue/pricing/
9. AWS Glue Documentation — *AWS Glue for Ray availability change*: https://docs.aws.amazon.com/glue/latest/dg/awsglue-ray-jobs-availability-change.html
