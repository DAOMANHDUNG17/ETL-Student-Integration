# Thiết kế module Load (`etl/load.py`)

> **Phụ trách:** Hùng (Module Load) · **Hạng mục:** L05–L14, L16 (Giai đoạn 2)  
> **Căn cứ:** `docs/data_contract.md` v1.0 (mục 6, 8, 9), `docs/transform_design.md` (DOC-02), `sql/create_target.sql`, `AGENTS.md`.

---

## 1. Phạm vi và giao diện công khai

Module `etl/load.py` hoạt động độc lập, không import code của Extract (`etl/extract.py`, `etl/config.py`) hay Transform (`etl/transform.py`). Load nhận dữ liệu **đã được Transform làm sạch và xác thực**, sau đó nạp an toàn vào CSDL đích `etl_reporting`.

### 1.1. `connect_target(env_path=None)`
- **Mục đích:** Mở kết nối ghi riêng tới CSDL đích `etl_reporting`, tách biệt hoàn toàn với kết nối đọc nguồn của module Extract.
- **Đọc cấu hình:** Đọc tệp `.env` ở thư mục gốc repo bằng `python-dotenv` (`dotenv_values`), chỉ sử dụng đúng 5 biến:
  - `TARGET_DB_HOST`
  - `TARGET_DB_PORT`
  - `TARGET_DB_NAME`
  - `TARGET_DB_USER`
  - `TARGET_DB_PASSWORD`
- **Kiểm tra cấu hình trước khi kết nối:** Nếu thiếu hoặc để trống bất kỳ biến nào trong 5 biến trên (hoặc `TARGET_DB_PORT` không phải số nguyên), hàm ném `ValueError` nêu rõ tên biến thiếu/sai và **không** gọi `mysql.connector.connect`. Hàm không đọc và không kiểm tra nhóm biến `SOURCE_DB_*`.
- **Tham số kết nối:** `connection_timeout=5`, `autocommit=False`.

### 1.2. `load(transformed, target_conn)`
- **Đầu vào:**
  - `transformed`: `dict` do `transform()` trả về. Load chỉ đọc `transformed["students"]` và `transformed["payments"]`, bỏ qua hoàn toàn `transformed["rejected"]` và không sửa đổi dict đầu vào:
    - Mỗi bản ghi `students`: `{"student_id": str, "full_name": str, "class_code": str}`
    - Mỗi bản ghi `payments`: `{"payment_id": str, "student_id": str, "paid_on": datetime.date, "amount_vnd": int}`
  - `target_conn`: kết nối MySQL tới CSDL đích (từ `connect_target()`).
- **Đầu ra (chỉ trả về sau khi `commit()` thành công):**
  ```python
  {
      "inserted": int,   # Tổng số bản ghi thêm mới ở cả 2 bảng
      "updated": int,    # Tổng số bản ghi cập nhật ở cả 2 bảng
      "unchanged": int,  # Tổng số bản ghi giống hệt, giữ nguyên ở cả 2 bảng
      "by_table": {
          "students": {"inserted": int, "updated": int, "unchanged": int},
          "payments": {"inserted": int, "updated": int, "unchanged": int},
      },
  }
  ```

### 1.3. Ngoại lệ `CommitUnknownError`
- Lớp `CommitUnknownError(RuntimeError)` được định nghĩa trong `etl/load.py`.
- Được ném ra khi xảy ra lỗi kết nối trong lúc gọi `target_conn.commit()`; thông điệp lỗi luôn chứa chuỗi `COMMIT_UNKNOWN`.

---

## 2. Quy tắc nạp dữ liệu (Upsert không xóa)

Với từng bản ghi hợp lệ theo khóa chính (`student_id` ở `students`, `payment_id` ở `payments`), `load()` thực thi câu lệnh SQL có tham số (`%s`, không ghép chuỗi để tránh SQL injection và lỗi ký tự đặc biệt):

| Trường hợp so với CSDL đích | Hành động SQL | Đếm vào chỉ số |
| --- | --- | --- |
| Khóa chính chưa tồn tại | `INSERT INTO ... VALUES (%s, ...)` | `inserted` |
| Khóa chính đã tồn tại, khác ít nhất 1 trường nghiệp vụ | `UPDATE ... SET ... WHERE <pk> = %s` | `updated` |
| Khóa chính đã tồn tại, mọi trường nghiệp vụ giống hệt | Không ghi gì thêm | `unchanged` |

### 2.1. So sánh cùng kiểu dữ liệu
- MySQL trả cột `amount_vnd` (`DECIMAL(12,0)`) dưới dạng `decimal.Decimal` (ví dụ `Decimal('8500000')`), trong khi Transform truyền vào kiểu `int` (`8500000`); cột `paid_on` (`DATE`) trả về `datetime.date`.
- `etl/load.py` chuẩn hóa cả hai vế về cùng kiểu trước khi so sánh (`int(db_amount) == int(amount_vnd)` và `_normalize_date(db_paid_on) == _normalize_date(paid_on)`). Nhờ đó lần chạy lại với cùng dữ liệu (TC04) luôn nhận diện chính xác `unchanged`, không bị đếm nhầm thành `updated`.

### 2.2. Vì sao tuyệt đối không xóa (`DELETE`)
1. **Đúng hợp đồng dữ liệu (`docs/data_contract.md` mục 6):** Các bản ghi đã có trong `etl_reporting` nhưng vắng mặt ở lô hiện tại hoặc bị Transform loại (ví dụ vì dữ liệu nguồn lỗi tạm thời) phải được giữ nguyên, không bị xóa mất lịch sử báo cáo.
2. **An toàn theo phân quyền tối thiểu:** Tài khoản ghi `etl_target_writer` chỉ được cấp `SELECT, INSERT, UPDATE` trên `etl_reporting.*` (không có `DELETE`). Trong mã nguồn `etl/load.py` hoàn toàn không tồn tại câu lệnh `DELETE`.

---

## 3. Thứ tự nạp, Transaction, Rollback và `COMMIT_UNKNOWN`

### 3.1. Thứ tự nạp: `students` trước, `payments` sau
- Bảng `payments` có khóa ngoại `fk_payments_student` tham chiếu `students(student_id)`.
- Do đó, `load()` bắt buộc xử lý xong toàn bộ danh sách `students` trước, rồi mới xử lý danh sách `payments` để đảm bảo khóa ngoại luôn thỏa mãn trong cùng lô nạp.

### 3.2. Một transaction duy nhất và Rollback
- Nếu `target_conn.autocommit` đang là `True`, `load()` chuyển về `False` trước khi ghi.
- Toàn bộ thao tác trên cả `students` và `payments` chạy trong **một transaction duy nhất** và chỉ gọi `target_conn.commit()` một lần duy nhất ở cuối.
- Nếu phát sinh bất kỳ lỗi nào trước `commit()` (ví dụ lỗi khóa ngoại 1452 khi ghi `payments` sau khi đã ghi `students`):
  1. Gọi `target_conn.rollback()` để hủy toàn bộ thay đổi dở dang (kể cả phần `students` đã ghi trước đó).
  2. Đóng cursor an toàn trong khối `finally`.
  3. Ném lại đúng ngoại lệ gốc và **không** trả về số đếm ghi thành công.

### 3.3. Cơ chế và quy trình xử lý `COMMIT_UNKNOWN`
- Khi lỗi kết nối xảy ra **trong lúc** gọi `target_conn.commit()` (như `mysql.connector.errors.OperationalError`, `InterfaceError` hoặc lỗi socket `ConnectionError`/`TimeoutError`/`OSError`), phía client không thể biết giao dịch đã được MySQL xác nhận hoàn tất trên đĩa hay chưa trước khi đứt kết nối.
- `load()` **không** tự động chạy lại và **không** báo số đếm như thể đã thành công, mà ném `CommitUnknownError` với thông điệp chứa `COMMIT_UNKNOWN` để CLI ghi trạng thái `COMMIT_UNKNOWN` vào `summary.json`.
- **Quy trình xử lý vận hành khi gặp `COMMIT_UNKNOWN`:**
  1. **Kiểm tra trạng thái CSDL đích trước khi chạy lại:** Truy vấn số bản ghi trong `etl_reporting.students`, `etl_reporting.payments` và kiểm tra view `etl_reporting.v_student_payment_summary` để xác nhận lô vừa rồi đã vào CSDL hay chưa.
  2. **Chạy lại an toàn khi cần:** Vì `load()` có tính **idempotent** (so khóa chính và giữ nguyên bản ghi giống hệt, không tạo trùng và không xóa), việc chạy lại đúng lô dữ liệu đó là an toàn:
     - Nếu giao dịch trước đó đã commit thành công trên server, lần chạy lại sẽ trả về toàn bộ là `unchanged` (`inserted=0, updated=0`).
     - Nếu giao dịch trước đó chưa commit, lần chạy lại sẽ nạp đầy đủ dữ liệu còn thiếu.

---

## 4. Kết quả kiểm thử thực tế

### 4.1. Unit test tự động (mock, không cần MySQL)
- **Môi trường:** Python `3.14.10`, `pytest 9.2.0` (chạy trên máy không cần kết nối MySQL).
- **Tệp test:** `tests/test_load.py` (17 test mới phủ đủ 8 nhóm yêu cầu G8a: đích rỗng, `Decimal` `unchanged`, cập nhật 1 trường ở `payments` và `students`, thứ tự `students` trước `payments`, rollback khi lỗi ghi `payments`, `CommitUnknownError` với `OperationalError`/`InterfaceError`, không có `DELETE` và giữ bản ghi vắng mặt, bỏ qua `rejected` + SQL tham số `%s`, kiểm tra đủ 5 biến `TARGET_DB_*` + sai kiểu port + tách khỏi `SOURCE_DB_*`).
- **Kết quả chạy thật:**
  - `.venv/bin/python -m pytest -q`: **`108 passed in 0.23s`** (91 test sẵn có + 17 test mới).
  - `.venv/bin/pytest -q`: **`108 passed in 0.21s`**.

### 4.2. Kiểm thử tích hợp với MySQL 8.4 thật (`etl-mysql84` — MySQL `8.4.13`)
Nguồn đầu vào: bộ dữ liệu chuẩn `tests/fixtures/transform/` (25 SV + 35 TT → Transform ra **21 SV + 30 TT hợp lệ, 9 dòng loại**), kết nối ghi bằng tài khoản `etl_target_writer@127.0.0.1` qua `connect_target()`.

| Bước / TC | Kịch bản kiểm thử | Kết quả thực tế ghi nhận | Trạng thái |
| --- | --- | --- | --- |
| **Bước A** | Làm rỗng bảng đích bằng `root` | `sv = 0`, `tt = 0` | PASS |
| **Bước B (TC07)** | Lô lỗi gồm `SV0001` hợp lệ + `P0001` trỏ tới `SV9999` không tồn tại | Ném `IntegrityError 1452 (23000)`; rollback toàn bộ, kiểm lại đích: `sv = 0`, `tt = 0` | PASS |
| **Bước C (TC01 + TC03)** | Chạy lần 1 trên đích rỗng với dữ liệu 21 SV + 30 TT (9 loại) | `inserted=51, updated=0, unchanged=0` (`students`: 21/0/0; `payments`: 30/0/0). View `v_student_payment_summary`: `SV0001` = **2 khoản / 9.700.000**, `SV0021` = **0 khoản / 0** | PASS |
| **Bước D (TC04)** | Chạy lần 2 với cùng dữ liệu nguồn | `inserted=0, updated=0, unchanged=51` (`students`: 0/0/21; `payments`: 0/0/30). Đích vẫn đúng `sv = 21`, `tt = 30` (không tạo trùng) | PASS |
| **Bước E (TC05)** | Đổi `P0001` từ `8.500.000` → `8.600.000` rồi chạy lại | `inserted=0, updated=1, unchanged=50` (`students`: 0/0/21; `payments`: 0/1/29). View: `SV0001` = **2 khoản / 9.800.000** | PASS |
| **Bước F** | Trả đích về bộ dữ liệu chuẩn (`P0001` về lại `8.500.000`) | `inserted=0, updated=1, unchanged=50`. View: `SV0001` = **2 khoản / 9.700.000**, `SV0021` = **0 khoản / 0** | PASS |
