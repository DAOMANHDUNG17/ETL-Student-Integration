# Cơ sở lý thuyết: Tích hợp dữ liệu và quy trình ETL

- Bản nháp 0.1, Claude soạn ngày 05/12/2026 làm chương lý thuyết cho báo cáo cuối. Nhóm đọc lại, sửa văn phong và bổ sung trích dẫn theo yêu cầu của giảng viên.
- Mỗi mục có đoạn **"Áp dụng trong đồ án"** để nối lý thuyết với mã nguồn trên nhánh `develop` (@3fa6efa).

## 1. Tích hợp hệ thống và tích hợp dữ liệu

Trong một tổ chức, mỗi phòng ban thường dùng phần mềm riêng. Phòng đào tạo quản lý hồ sơ sinh viên, phòng tài chính quản lý học phí. Dữ liệu của hai bên nằm ở hai nơi, hai định dạng và không theo cùng quy ước. **Tích hợp dữ liệu** là đưa dữ liệu từ nhiều nguồn về một nơi thống nhất để có thể truy vấn và báo cáo chung.

Có ba cách tích hợp phổ biến:

| Cách tích hợp | Mô tả ngắn | Khi nào dùng |
|---|---|---|
| Hợp nhất (consolidation) | Sao chép dữ liệu về một kho trung tâm theo lô | Báo cáo tổng hợp, dữ liệu không cần tức thời |
| Liên kết (federation / virtualization) | Truy vấn trực tiếp các nguồn, không sao chép | Cần dữ liệu mới nhất, khối lượng truy vấn nhỏ |
| Lan truyền (propagation) | Đẩy thay đổi từ nguồn sang đích theo sự kiện | Cần đồng bộ gần thời gian thực |

**Áp dụng trong đồ án:** nhóm dùng cách hợp nhất theo lô. Hai nguồn là tệp CSV sinh viên và bảng MySQL `finance_src.payments`. Đích là CSDL `etl_reporting` với view `v_student_payment_summary` để báo cáo tổng tiền đã nộp của từng sinh viên.

## 2. Khái niệm ETL

ETL là viết tắt của **Extract – Transform – Load**, quy trình ba bước đưa dữ liệu từ nguồn vào kho đích.

1. **Extract (trích xuất):** đọc dữ liệu từ các nguồn và giữ nguyên giá trị thô. Không sửa dữ liệu nghiệp vụ ở bước này để còn đối chiếu được với nguồn.
2. **Transform (biến đổi):** làm sạch, chuẩn hóa định dạng, kiểm tra quy tắc nghiệp vụ, xử lý trùng lặp, loại bản ghi sai và ghi lý do.
3. **Load (nạp):** ghi dữ liệu hợp lệ vào đích theo khóa định danh và chính sách cập nhật đã thống nhất.

### ETL và ELT

| Tiêu chí | ETL | ELT |
|---|---|---|
| Thứ tự | Biến đổi trước khi nạp | Nạp dữ liệu thô trước, biến đổi trong kho đích |
| Nơi biến đổi | Chương trình hoặc công cụ ETL riêng | Sức mạnh tính toán của kho dữ liệu (thường trên cloud) |
| Dữ liệu ở đích | Chỉ dữ liệu đã sạch | Có cả dữ liệu thô |
| Phù hợp | Quy tắc chặt, đích nhỏ, cần kiểm soát chất lượng trước khi ghi | Khối lượng lớn, kho dữ liệu cloud mạnh |

**Áp dụng trong đồ án:** nhóm chọn ETL vì đích là MySQL nhỏ và chỉ được chứa dữ liệu đã kiểm tra. Ba bước tương ứng ba module `etl/extract.py`, `etl/transform.py`, `etl/load.py`, được điều phối bởi CLI `python -m etl run`.

## 3. Chất lượng dữ liệu

Dữ liệu nguồn thường có lỗi. Các chiều chất lượng hay dùng để kiểm tra:

| Chiều chất lượng | Câu hỏi | Ví dụ trong đồ án |
|---|---|---|
| Đầy đủ (completeness) | Trường bắt buộc có giá trị không? | `MISSING_REQUIRED` |
| Hợp lệ (validity) | Giá trị có đúng định dạng và miền giá trị? | `INVALID_STUDENT_ID` (SV01), `INVALID_DATE`, `AMOUNT_OUT_OF_RANGE` |
| Duy nhất (uniqueness) | Một thực thể có bị ghi nhiều lần? | `DUPLICATE_IDENTICAL`, `DUPLICATE_CONFLICT` |
| Nhất quán / toàn vẹn tham chiếu | Bản ghi có tham chiếu tới đối tượng tồn tại? | `STUDENT_NOT_IN_BATCH` |

### Chuẩn hóa

Chuẩn hóa là đưa các cách viết khác nhau của cùng một giá trị về một dạng chuẩn duy nhất. Ví dụ `' sv-0001 '`, `'SV 0001'`, `'sv0001'` đều thành `SV0001`. Ngày `15/03/2026` và `2026-03-15` đều thành kiểu ngày `2026-03-15`. Quy tắc chuẩn hóa phải rõ ràng và không được "đoán" thay người dùng: nhóm không tự thêm số 0 nên `SV01` bị loại thay vì đoán thành `SV0001`.

### Xử lý trùng lặp

- **Trùng giống hệt:** cùng khóa, cùng dữ liệu. Giữ bản ghi đầu tiên, loại các bản sau với lý do `DUPLICATE_IDENTICAL`.
- **Trùng mâu thuẫn:** cùng khóa nhưng dữ liệu khác. Không biết bản nào đúng nên loại tất cả với lý do `DUPLICATE_CONFLICT`, để người phụ trách nguồn sửa.

Nhóm kiểm tra tính hợp lệ **trước** khi xét trùng, nhờ đó một dòng sai định dạng không làm dòng đúng bị coi là trùng mâu thuẫn.

## 4. Khóa định danh và chính sách cập nhật

**Khóa định danh** (business key) là trường xác định duy nhất một thực thể trong nghiệp vụ, độc lập với vị trí dòng trong tệp. Đồ án dùng `student_id` (dạng SV0001) cho sinh viên và `payment_id` (dạng P0001) cho thanh toán. Chúng là khóa chính ở bảng đích.

**Chính sách cập nhật** quy định cách xử lý khi khóa đã có ở đích:

| Chính sách | Hành vi | Đánh giá |
|---|---|---|
| Ghi đè toàn bộ (truncate & load) | Xóa hết rồi nạp lại | Đơn giản nhưng mất dữ liệu nếu lô sau thiếu |
| Chỉ thêm (append) | Luôn chèn dòng mới | Chạy lại sẽ tạo trùng |
| **Upsert** | Khóa mới thì thêm, khóa cũ có thay đổi thì cập nhật, giống hệt thì giữ nguyên | Chạy lại không tạo trùng, giữ dữ liệu cũ |
| Lưu lịch sử (SCD loại 2) | Giữ mọi phiên bản cũ kèm thời gian hiệu lực | Cần khi phải tra cứu giá trị trong quá khứ |

Trong lý thuyết kho dữ liệu, cách ghi đè giá trị cũ bằng giá trị mới khi khóa trùng gọi là **Slowly Changing Dimension loại 1 (SCD Type 1)**.

**Áp dụng trong đồ án:** nhóm dùng upsert kiểu SCD loại 1 và **không xóa** bản ghi đích khi nguồn thiếu hoặc bị loại. Tài khoản ghi `etl_target_writer` không có quyền DELETE, nên quy tắc này được CSDL bảo vệ chứ không chỉ dựa vào mã. Load trả về ba số `inserted / updated / unchanged`.

## 5. Tính lũy đẳng (idempotency) và chạy lại

Một quy trình **lũy đẳng** nếu chạy nhiều lần với cùng đầu vào cho cùng một trạng thái đích như chạy một lần. Đây là yêu cầu bắt buộc của đề ("chạy ít nhất 2 lần không tạo trùng"), vì trong thực tế lô thường phải chạy lại sau sự cố.

**Áp dụng trong đồ án:** lần chạy đầu trên đích rỗng cho 51 thêm mới, 0 cập nhật, 0 giữ nguyên (TC01). Lần chạy thứ hai với cùng nguồn cho 0/0/51 (TC04). Khi sửa số tiền P0001, lần chạy sau cho 0/1/50 (TC05).

## 6. Giao dịch và xử lý lỗi

**Giao dịch (transaction)** gom nhiều câu lệnh ghi thành một khối "tất cả hoặc không có gì" theo tính chất ACID. Nếu lỗi giữa chừng, toàn bộ thay đổi được hoàn tác (rollback), đích không bị nửa vời.

Có một trường hợp đặc biệt: mất kết nối **đúng lúc commit**. Khi đó chương trình không biết CSDL đã ghi hay chưa. Báo "thất bại" có thể sai, báo "thành công" cũng có thể sai. Cách an toàn là báo trạng thái riêng và yêu cầu kiểm tra đích trước khi chạy lại.

**Áp dụng trong đồ án:** Load ghi `students` trước rồi `payments` trong **một giao dịch**. Lỗi khóa ngoại 1452 làm rollback toàn bộ (TC07). Mất kết nối lúc commit cho trạng thái `COMMIT_UNKNOWN`, mã thoát 3, và các số đếm để `null`.

## 7. Truy vết, nhật ký loại và lưu kết quả từng bước

Để kiểm toán được, mỗi bản ghi phải truy ngược về nguồn (data lineage). Mỗi lần chạy cần có mã định danh và lưu lại đầu ra trung gian.

**Áp dụng trong đồ án:**

- Mỗi bản ghi giữ `source_row_id`: số dòng vật lý trong CSV (dòng dữ liệu đầu là 2) hoặc ID dòng MySQL.
- Mỗi lần chạy có `run_id` dạng `YYYYMMDD-HHMMSS-<6 hex>` và thư mục `runs/<run_id>/` chứa:
  - `extract_students.jsonl`, `extract_payments.jsonl` (kết quả Extract),
  - `valid_students.csv`, `valid_payments.csv`, `rejected.csv` (kết quả Transform),
  - `summary.json` (15 trường tổng hợp, trạng thái, bước lỗi).
- `rejected.csv` ghi nguồn, vị trí, khóa, mã lý do và diễn giải cho 9 dòng bị loại.

## 8. Bảo mật trong ETL

- **Quyền tối thiểu:** tài khoản đọc nguồn chỉ có SELECT và phiên ở chế độ READ ONLY. Tài khoản ghi đích chỉ có SELECT, INSERT, UPDATE.
- **Tách thông tin đăng nhập khỏi mã nguồn:** mật khẩu nằm trong `.env` cục bộ, không commit lên Git.
- **Không lộ thông tin trong nhật ký:** `error_message` trong `summary.json` chỉ ghi loại lỗi và mô tả ngắn, không ghi nguyên văn thông báo của driver.
- **Dữ liệu giả lập:** bộ mẫu là dữ liệu tạo ra cho bài tập, không chứa thông tin sinh viên thật.

## 9. Ba cách triển khai ETL

| Cách | Đặc điểm | Ví dụ |
|---|---|---|
| Script tự viết | Toàn quyền quy tắc, dễ kiểm thử, phải tự lo lập lịch và giám sát | Python + mysql-connector |
| Công cụ on-premises | Giao diện thiết kế luồng, cài trên máy chủ của tổ chức | Apache NiFi, Talend, Pentaho |
| Dịch vụ cloud | Hạ tầng do nhà cung cấp quản lý, trả theo mức dùng | AWS Glue, Azure Data Factory, Google Dataflow |

So sánh chi tiết ba đại diện Python Script, Apache NiFi và AWS Glue nằm ở tài liệu C07.

## Tài liệu tham khảo (đề xuất, nhóm kiểm tra lại định dạng trích dẫn)

1. R. Kimball, J. Caserta. *The Data Warehouse ETL Toolkit*. Wiley, 2004.
2. R. Kimball, M. Ross. *The Data Warehouse Toolkit*, 3rd ed. Wiley, 2013 (Slowly Changing Dimensions).
3. Oracle MySQL. *MySQL 8.4 Reference Manual*, mục InnoDB và Transactions: https://dev.mysql.com/doc/refman/8.4/en/
4. Python Software Foundation. *Python 3 Documentation*: https://docs.python.org/3/
5. Tài liệu E13, T15, L15 và C07 của nhóm.
