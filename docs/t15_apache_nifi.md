# Nghiên cứu công cụ ETL: Apache NiFi (T15)

- Người phụ trách: Dũng (Transform). Bản nháp 0.1 do Claude soạn ngày 05/12/2026, Dũng đọc lại và sửa trước khi commit.
- Phạm vi: nghiên cứu lý thuyết, **không** triển khai NiFi thật trong đồ án. Các luồng dưới đây là thiết kế giả định để so sánh với Python Script (E13) và AWS Glue (L15).
- Thông tin phiên bản tra trên trang chính thức ngày 05/12/2026. Điểm ghi **[Cần kiểm tra]** là chưa có tài liệu chính thức xác nhận.

## 1. Apache NiFi là gì và hoạt động như thế nào?

Apache NiFi là phần mềm mã nguồn mở của Apache Software Foundation, giấy phép Apache 2.0, dùng để tự động hóa luồng dữ liệu giữa các hệ thống. Người dùng thiết kế luồng bằng giao diện web kéo thả thay vì viết toàn bộ bằng mã. Bản mới nhất trên trang tải là **NiFi 2.13.0** (ngày 26/11/2026). Dòng 1.x đã dừng ở 1.28.1. NiFi 2.x **yêu cầu Java 21** và chạy được trên Linux, Unix, Windows và macOS.

### Các khái niệm cốt lõi

| Khái niệm | Ý nghĩa |
|---|---|
| FlowFile | Đơn vị dữ liệu chạy trong luồng, gồm nội dung (ví dụ một tệp CSV) và thuộc tính (tên tệp, `statement.type`…) |
| Processor | Khối xử lý một việc: đọc tệp, truy vấn CSDL, chuyển định dạng, ghi CSDL… NiFi có sẵn vài trăm processor |
| Relationship | Lối ra của processor như `success`, `failure`, `retry`. Nối mỗi lối ra tới bước tiếp theo, nhờ đó tách được luồng lỗi |
| Connection / hàng đợi | Đường nối giữa hai processor, có hàng đợi và cơ chế **back pressure** (tạm dừng nguồn khi hàng đợi đầy) |
| Controller Service | Dịch vụ dùng chung, ví dụ pool kết nối CSDL (`DBCPConnectionPool`), Record Reader/Writer cho CSV và JSON |
| Record Reader / Writer | Đọc và ghi dữ liệu theo bản ghi có lược đồ (schema), giúp xử lý CSV/JSON theo cột thay vì theo dòng văn bản |
| Parameter Context | Bộ tham số dùng chung cho luồng. Tham số có thể đánh dấu **nhạy cảm** (sensitive) để giấu mật khẩu |
| Data Provenance | Nhật ký truy vết từng FlowFile: đi qua processor nào, thay đổi gì, lúc nào |

### Cơ chế hoạt động tổng quát

1. Processor nguồn (ví dụ `GetFile`, `QueryDatabaseTableRecord`) tạo FlowFile theo lịch chạy.
2. FlowFile đi qua các processor biến đổi. Mỗi processor đẩy kết quả ra relationship phù hợp.
3. Processor đích (ví dụ `PutDatabaseRecord`, `PutFile`) ghi dữ liệu ra hệ thống đích.
4. Mỗi bước được ghi vào Data Provenance. Người vận hành xem hàng đợi, lỗi và số lượng trực tiếp trên giao diện.

Mỗi processor được lập lịch riêng theo **Timer driven** (chu kỳ cố định) hoặc **CRON driven** (biểu thức cron).

## 2. Thiết kế luồng nếu triển khai ETL Student Integration bằng NiFi

```mermaid
flowchart LR
    subgraph Extract
      A["GetFile<br/>students.csv"] --> A2["ConvertRecord<br/>CSV → JSON, giữ số dòng"]
      B["QueryDatabaseTableRecord<br/>finance_src.payments"] --> B2["UpdateRecord<br/>thêm source"]
    end
    subgraph Transform
      A2 --> T1["UpdateRecord<br/>chuẩn hóa mã SV, họ tên, lớp"]
      B2 --> T2["UpdateRecord<br/>chuẩn hóa mã, ngày, số tiền"]
      T1 --> V1["ValidateRecord / QueryRecord<br/>tách hợp lệ và lỗi"]
      T2 --> V2["QueryRecord + LookupRecord<br/>kiểm tra SV có trong lô"]
    end
    subgraph Load
      V1 -->|valid| L1["PutDatabaseRecord<br/>UPSERT students"]
      L1 --> L2["PutDatabaseRecord<br/>UPSERT payments"]
      V2 -->|valid| L2
      V1 -->|invalid| R["PutFile<br/>rejected.csv"]
      V2 -->|invalid| R
    end
```

### Chi tiết từng bước

| Bước | Processor đề xuất | Tương ứng trong bản Python |
|---|---|---|
| Đọc CSV sinh viên (25 dòng) | `GetFile` hoặc `ListFile` + `FetchFile`, rồi `ConvertRecord` với CSVReader | `extract.read_students_csv()` |
| Đọc thanh toán MySQL (35 dòng) | `QueryDatabaseTableRecord` qua `DBCPConnectionPool` dùng tài khoản `etl_source_reader` | `extract.read_payments()` |
| Chuẩn hóa mã SV, ngày, số tiền | `UpdateRecord` với RecordPath và Expression Language (`toUpper`, `trim`, `toDate`…) | `transform.normalize_*()` |
| Kiểm tra định dạng, khoảng số tiền | `ValidateRecord` theo schema, hoặc `QueryRecord` với câu SQL lọc dòng | `INVALID_STUDENT_ID`, `INVALID_DATE`, `AMOUNT_OUT_OF_RANGE` |
| Trùng khóa | `QueryRecord` gom nhóm theo khóa trong một FlowFile. Phân biệt `DUPLICATE_IDENTICAL` và `DUPLICATE_CONFLICT` khó làm chỉ bằng processor chuẩn → nhiều khả năng cần `ExecuteScript` hoặc Python processor **[Đề xuất]** | `DUPLICATE_IDENTICAL`, `DUPLICATE_CONFLICT` |
| Thanh toán thiếu sinh viên trong lô | `LookupRecord` tra mã SV hợp lệ, hoặc `QueryRecord` JOIN khi gộp hai luồng **[Đề xuất]** | `STUDENT_NOT_IN_BATCH` |
| Ghi đích | `PutDatabaseRecord` với Statement Type = `UPSERT`, Database Type = `MySQL`, khóa là khóa chính | `load.upsert_*()` |
| Nhật ký loại | Luồng `invalid`/`failure` → `UpdateRecord` thêm mã lý do → `PutFile` ra `rejected.csv` | `runs/<run_id>/rejected.csv` |
| Tóm tắt lần chạy | Không có sẵn `summary.json`. Có thể dựng bằng `MergeRecord` + `PutFile`, hoặc đọc số liệu từ Provenance **[Đề xuất]** | `summary.json` của CLI |

### Những điểm khác biệt so với bản Python của nhóm

- **Giao dịch:** `PutDatabaseRecord` chạy mọi bản ghi của **một FlowFile** trong một giao dịch. Bảng `students` và `payments` là hai processor nên là **hai giao dịch riêng**. Bản Python ghi cả hai bảng trong một giao dịch (L07). Muốn giữ đúng tính chất này trong NiFi phải dùng một processor gửi cả hai câu lệnh hoặc viết script riêng **[Đề xuất]**.
- **UPSERT trên MySQL:** tài liệu `PutDatabaseRecord` có kiểu `UPSERT` và có tùy chọn Database Type = MySQL, nhưng lưu ý một số loại CSDL không hỗ trợ mọi kiểu lệnh. **[Cần kiểm tra]** bằng chạy thử với MySQL 8.4 trước khi khẳng định.
- **Đếm insert / update / unchanged:** `PutDatabaseRecord` không tách sẵn ba số này như CLI (TC01 51/0/0, TC04 0/0/51). Muốn có phải truy vấn đích trước và sau khi ghi.
- **Quyền DELETE:** NiFi có kiểu `DELETE`, nhưng tài khoản `etl_target_writer` không có quyền này nên chính sách "không xóa" vẫn được CSDL bảo vệ.

## 3. Ưu điểm và nhược điểm của Apache NiFi

### Ưu điểm

- **Miễn phí, mã nguồn mở**, giấy phép Apache 2.0, cài trên máy của nhóm hoặc máy chủ nội bộ (on-premises).
- **Thiết kế trực quan:** luồng hiện trên giao diện, người không quen lập trình vẫn đọc được dữ liệu đi đâu.
- **Nhiều processor có sẵn** cho tệp, CSDL qua JDBC, HTTP, hàng đợi tin nhắn… Thêm nguồn mới chủ yếu là cấu hình.
- **Truy vết tốt:** Data Provenance cho biết từng FlowFile đi qua những bước nào, có thể xem nội dung trước và sau.
- **Chịu tải và tách lỗi:** hàng đợi, back pressure, relationship `failure`/`retry` giúp tách dòng lỗi mà luồng chính vẫn chạy.

### Nhược điểm

- **Nặng so với bài toán nhỏ:** cần Java 21, chạy một dịch vụ web thường trực, tốn RAM hơn một lần chạy script.
- **Quy tắc nghiệp vụ phức tạp khó diễn đạt** bằng processor chuẩn, ví dụ phân biệt trùng giống với trùng mâu thuẫn hay chỉ nhận thanh toán của sinh viên hợp lệ trong cùng lô. Thường phải thêm script.
- **Kiểm thử tự động khó hơn:** luồng lưu dạng cấu hình JSON, không chạy bằng pytest như 119 test của nhóm. Review thay đổi qua Git cũng khó đọc hơn mã Python.
- **Python processor còn beta:** NiFi 2.x hỗ trợ processor viết bằng Python 3.10–3.12, nhưng tài liệu quản trị khuyên không dùng cho production. Máy Dũng đang chạy Python 3.14.
- **Cần học thêm** khái niệm riêng (FlowFile, Controller Service, Expression Language, RecordPath).

## 4. Bảng tiêu chí đánh giá chung (Apache NiFi)

Cùng tám tiêu chí và thứ tự với E13 và L15 để tổng hợp C07.

| Tiêu chí | Đánh giá đối với Apache NiFi |
|---|---|
| **Chi phí** | Phần mềm miễn phí (Apache 2.0). Chi phí nằm ở máy chủ chạy thường trực (Java 21, RAM), thời gian cấu hình và vận hành. Với lô 60 bản ghi, không tốn tiền dịch vụ nhưng tốn tài nguyên hơn script. |
| **Cài đặt** | Tải bản nhị phân, cài Java 21, chạy dịch vụ NiFi. Thêm JDBC driver MySQL, cấu hình `DBCPConnectionPool`, Record Reader/Writer và từng processor. Mặc định NiFi chỉ nghe ở 127.0.0.1 và dùng HTTPS cổng 8443. |
| **Kỹ năng cần có** | Hiểu FlowFile, processor, relationship, Controller Service, Expression Language, RecordPath và SQL. Cần script (Groovy/Python) cho quy tắc trùng khóa phức tạp. Ít viết mã hơn Python nhưng phải học công cụ. |
| **Xử lý lỗi / chạy lại** | Có relationship `failure`/`retry`, hàng đợi giữ FlowFile lỗi, tùy chọn Rollback On Failure, phát lại từ Provenance. Mỗi FlowFile ghi trong một giao dịch, nhưng ghi hai bảng là hai giao dịch. Chạy lại không tạo trùng nhờ UPSERT theo khóa chính **[Cần kiểm tra với MySQL]**. |
| **Lập lịch** | Có sẵn trong từng processor: Timer driven hoặc CRON driven. Không cần Task Scheduler hay cron của hệ điều hành. |
| **Giám sát** | Giao diện hiển thị số FlowFile vào/ra, hàng đợi, bulletin lỗi theo thời gian thực. Data Provenance truy vết từng bản ghi. Có thể gửi số liệu sang hệ thống giám sát qua Reporting Task. |
| **Khối lượng dữ liệu phù hợp** | Từ nhỏ tới lớn, mạnh khi có nhiều nguồn, luồng liên tục hoặc dữ liệu đến theo sự kiện. Có cụm (cluster) để mở rộng. Với 60 bản ghi chạy theo lô thì dư năng lực. |
| **Bảo mật thông tin đăng nhập** | Mật khẩu CSDL đặt trong Parameter Context dạng sensitive hoặc thuộc tính nhạy cảm của Controller Service, được mã hóa bằng `nifi.sensitive.props.key`. Giao diện mặc định có đăng nhập (Single User) qua HTTPS. Vẫn dùng tài khoản riêng quyền tối thiểu như bản Python (`etl_source_reader`, `etl_target_writer`). |

## 5. Kết luận: khi nào nên chọn Apache NiFi?

### Nên chọn NiFi khi

- Có **nhiều nguồn và đích** cần kết nối, luồng chạy liên tục hoặc theo sự kiện.
- Cần **quan sát trực quan** và truy vết từng bản ghi cho người vận hành không chuyên lập trình.
- Tổ chức muốn chạy **tại chỗ (on-premises)**, không đưa dữ liệu lên đám mây, và có người quản trị máy chủ NiFi.

### Không nên chọn NiFi khi

- Dữ liệu nhỏ, chạy theo lô thỉnh thoảng như bộ mẫu 60 bản ghi của đồ án.
- Quy tắc nghiệp vụ chi tiết cần kiểm thử tự động và review mã (trùng giống/mâu thuẫn, ghi hai bảng trong một giao dịch, đếm insert/update/unchanged).
- Nhóm không có thời gian học và vận hành thêm một hệ thống chạy Java.

Vì vậy nhóm giữ **Python Script** cho đồ án. NiFi là lựa chọn hợp lý nếu sau này hệ thống có thêm nhiều nguồn dữ liệu sinh viên và cần một nền tảng tích hợp chạy tại chỗ.

## 6. Nguồn tham khảo (tra ngày 05/12/2026)

- Apache NiFi – Download (phiên bản 2.13.0, giấy phép): https://nifi.apache.org/download/
- Apache NiFi Administration Guide (Java 21, hệ điều hành, Python processor beta, HTTPS 8443, Single User, sensitive props key): https://nifi.apache.org/nifi-docs/administration-guide.html
- Apache NiFi User Guide: https://nifi.apache.org/nifi-docs/user-guide.html
- PutDatabaseRecord (Statement Type INSERT/UPDATE/UPSERT/INSERT_IGNORE/DELETE, giao dịch, Rollback On Failure): https://nifi.apache.org/components/org.apache.nifi.processors.standard.PutDatabaseRecord/
- QueryDatabaseTableRecord: https://nifi.apache.org/components/org.apache.nifi.processors.standard.QueryDatabaseTableRecord/
- QueryRecord: https://nifi.apache.org/components/org.apache.nifi.processors.standard.QueryRecord/
- Release Notes: https://cwiki.apache.org/confluence/spaces/NIFI/pages/60624477/Release+Notes
