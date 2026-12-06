# DOC-02 — Thiết kế module Transform

> [Bước 3 – Thiết kế] · Vai: Architect · Người phụ trách: Dũng · Bản nháp 0.1 (04/12/2026)
> Căn cứ: `docs/data_contract.md` v1.0 mục 5 (Proposed), Bảng phân công T01–T16, `docs/reviews/transform_contract_review.md`.
> Ký hiệu **[Đề xuất]** = chưa được nhóm chốt. Không đổi contract; các điểm này cần đưa vào contract v1.1.

## 1. Vào và ra

| | Nội dung |
|---|---|
| Hàm | `transform(extracted, run_dir)` trong `etl/transform.py` |
| Vào | `{"students": [...], "payments": [...]}` đúng như Extract trả về (giá trị thô, có `source_row_id`). Không sửa dict đầu vào. |
| Ra | `{"students": [...], "payments": [...], "rejected": [...]}` đúng tên trường trong contract |
| File ghi vào `run_dir` | `valid_students.csv`, `valid_payments.csv`, `rejected.csv`, `transform_stats.json` |
| Không làm | Kết nối CSDL, import code Extract/Load |
| Chạy riêng để kiểm thử | `python -m etl.transform <thư mục có extract_*.jsonl> [thư mục ra]` |

CSV ra: UTF-8 không BOM, dấu `,`, xuống dòng `\n`, header đúng tên trường contract. Ngày `YYYY-MM-DD`, tiền là số nguyên không dấu phân cách.

## 2. Ánh xạ trường (Data Mapping, T02)

| Nguồn | Trường thô | Trường ra | Quy tắc |
|---|---|---|---|
| CSV | `ma_sv` | `student_id` | Mã SV (mục 3.1) |
| CSV | `ho_ten` | `full_name` | Trim, gộp khoảng trắng, Unicode NFC, 1–120 ký tự |
| CSV | `lop` | `class_code` | Trim, gộp khoảng trắng, **viết hoa** [Đề xuất], 1–20 ký tự |
| MySQL | `payment_id` | `payment_id` | Mã TT (mục 3.1) |
| MySQL | `student_code` | `student_id` | Mã SV (mục 3.1) |
| MySQL | `paid_on_raw` | `paid_on` (`date`) | Mục 3.2 |
| MySQL | `amount_raw` | `amount_vnd` (`int`) | Mục 3.3 |

## 3. Quy tắc từng trường

1. **Mã SV / mã TT** (Dũng đồng ý, chờ nhóm chốt A2/A3): trim → viết hoa → cho phép **một** `-` hoặc một khoảng trắng giữa tiền tố và số → phải đúng `SV`+4 số / `P`+4 số. Không tự thêm số 0. Nhận: ` sv-0001 `, `Sv0001`, `SV 0001`, `p-0001`. Loại: `SV01`, `SV1`, `SV00001`, `0001`, `SV--0001`.
2. **Ngày** [Đề xuất A5]: chỉ 2 mẫu có số 0 đầu `YYYY-MM-DD`, `DD/MM/YYYY`; ngày phải có thật (`31/02/2026` loại, `29/02/2024` nhận); năm 1000–9999. Ngày tương lai **được nhận** (contract không cấm).
3. **Số tiền** [Đề xuất A6]: chỉ số nguyên viết liền (`8500000`). `4.500.000`, `4,500,000`, `100.5`, `4500000đ` → `INVALID_AMOUNT`. Số nguyên ≤ 0 hoặc > 999.999.999.999 → `AMOUNT_OUT_OF_RANGE`.
4. **Bắt buộc**: rỗng, chỉ khoảng trắng hoặc NULL → `MISSING_REQUIRED`.

## 4. Thứ tự xử lý (T08–T11)

1. **Kiểm từng dòng** theo thứ tự cột (SV: `ma_sv` → `ho_ten` → `lop`; TT: `payment_id` → `student_code` → `paid_on_raw` → `amount_raw`). Lỗi gặp **đầu tiên** là lý do chính. Dòng sai dừng ở đây, không tham gia bước 2.
2. **Lọc trùng** trên giá trị **đã chuẩn hóa**, khóa = `student_id` / `payment_id`:
   - mọi trường giống nhau → giữ dòng `source_row_id` nhỏ nhất, các dòng còn lại `DUPLICATE_IDENTICAL`;
   - có trường khác nhau → loại **cả nhóm** `DUPLICATE_CONFLICT`, diễn giải liệt kê các dòng trong nhóm.
3. **Tham chiếu**: thanh toán còn lại phải có `student_id` nằm trong danh sách SV **hợp lệ sau bước 2** của lô này → nếu không: `STUDENT_NOT_IN_BATCH` (kể cả SV đã có trong CSDL đích, hoặc SV bị loại vì xung đột).

## 5. Nhật ký loại (T12)

Cột: `source, source_row_id, record_key, reason_code, reason_detail`.
- `source`: `students` hoặc `payments` [Đề xuất B2] → dùng để đếm `rejected_students` / `rejected_payments` trong `summary.json`.
- `record_key`: khóa đã chuẩn hóa nếu đọc được; nếu không, giá trị thô đã trim (rỗng nếu thiếu).
- Sắp xếp: `students` trước, rồi theo `source_row_id`.

| Mã | Khi nào |
|---|---|
| `MISSING_REQUIRED` | Trường bắt buộc rỗng/NULL |
| `INVALID_STUDENT_ID` | `ma_sv` hoặc `student_code` sai dạng |
| `INVALID_PAYMENT_ID` | `payment_id` sai dạng |
| `INVALID_FULL_NAME` | Họ tên > 120 ký tự |
| `INVALID_CLASS_CODE` | Mã lớp > 20 ký tự |
| `INVALID_DATE` | Sai mẫu ngày hoặc ngày không có thật |
| `DATE_OUT_OF_RANGE` | Năm ngoài 1000–9999 |
| `INVALID_AMOUNT` | Không phải số nguyên viết liền |
| `AMOUNT_OUT_OF_RANGE` | Số tiền < 1 hoặc > 999.999.999.999 |
| `DUPLICATE_IDENTICAL` | (contract) bản sao giống hệt |
| `DUPLICATE_CONFLICT` | (contract) cùng khóa, khác dữ liệu |
| `STUDENT_NOT_IN_BATCH` | (contract) thanh toán không có SV hợp lệ trong lô |

## 6. Thống kê (T13)

`transform_stats.json`: `input_students`, `input_payments`, `valid_students`, `valid_payments`, `rejected_students`, `rejected_payments`, `rejected_total`, `rejected_by_reason` (theo nguồn và mã). Hàm `transform()` vẫn chỉ trả 3 khóa như contract.

## 7. Kiểm thử (T14, TC02)

`tests/test_transform.py`: test từng quy tắc + biên, và bộ mẫu 25 + 35 dòng (`tests/fixtures/transform/`, sinh từ `students.csv` + `seed_source.sql` mới — dữ liệu **mock**, không phải output Extract thật).

Kỳ vọng TC02 trên bộ mẫu: 21 SV + 30 TT hợp lệ, 9 loại:

| Nguồn | Dòng | Mã |
|---|---|---|
| students | 23 | `DUPLICATE_IDENTICAL` (trùng dòng 2 ` sv-0001 `) |
| students | 24, 25 | `DUPLICATE_CONFLICT` (`SV0100` khác lớp) |
| students | 26 | `INVALID_STUDENT_ID` (`SV01`) |
| payments | 31, 32 | `DUPLICATE_IDENTICAL` (`P0003`, `P0004`) |
| payments | 33 | `INVALID_DATE` (`31/02/2026`) |
| payments | 34 | `AMOUNT_OUT_OF_RANGE` (`-4500000`) |
| payments | 35 | `STUDENT_NOT_IN_BATCH` (`SV9999`) |

## 8. Điểm cần nhóm chốt (đưa vào contract v1.1)

1. Quy tắc mã SV/TT (mục 3.1) — Dũng đã đồng ý.
2. Viết hoa `class_code`; NFC + gộp khoảng trắng cho họ tên.
3. Mẫu ngày chặt, nhận ngày tương lai.
4. Số tiền chỉ nhận số viết liền; số âm/0 là `AMOUNT_OUT_OF_RANGE`.
5. Danh sách mã lỗi mục 5 và giá trị `source`.
6. Không thêm `source_row_id` vào dòng hợp lệ (giữ đúng contract).

## Cổng duyệt
- [ ] Dũng đồng ý mục 3–5 (hoặc ghi điểm cần sửa)
- [ ] Hải/Hùng xem mục 1 và 5 (giá trị `source`, file ra) trước khi làm CLI/Load
- [ ] `pytest -q` chạy trên máy Dũng (Python 3.14) có kết quả thật
