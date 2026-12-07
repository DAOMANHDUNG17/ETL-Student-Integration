# Bước 4 — Kế hoạch task

| Mã | Task | Người làm | Branch | Phụ thuộc | Cách kiểm tra | Trạng thái |
|---|---|---|---|---|---|---|
| T01 | Khởi tạo repo, nhánh, hợp đồng dữ liệu v1.0 | Dũng | main/develop | — | Repo có cấu trúc, `docs/data_contract.md` | PASS |
| T02 | Dữ liệu nguồn giả lập (CSV 25 dòng, MySQL 35 dòng) | Hải | feature/extract | T01 | `COUNT(*)` = 35, 33 mã khác nhau | PASS |
| T03 | Extract: đọc CSV, MySQL chỉ đọc, ghi JSONL (E01–E10) | Hải | feature/extract | T02 | 12 test; 25/35 trên MySQL thật | PASS |
| T04 | Transform: chuẩn hóa, kiểm tra, lọc trùng, tham chiếu (T01–T14) | Dũng | feature/transform | T01 | 79 test; 21/30/9 | PASS |
| T05 | CSDL đích, view, tài khoản ghi (L01–L04, L13) | Hùng | feature/load | T01 | Script chạy 2 lần; DELETE bị từ chối 1142 | PASS |
| T06 | Load: upsert, một giao dịch, rollback, COMMIT_UNKNOWN (L05–L14) | Hùng | feature/load | T04, T05 | 17 test; TC07, TC01, TC04, TC05 | PASS |
| T07 | CLI `python -m etl run`, `summary.json`, TC06 (E11) | Hải | feature/extract | T03, T04, T06 | 11 test; TC01–TC06 qua CLI | PASS |
| T08 | Kiểm tra CSV trước khi nối MySQL (S1) | Hải | feature/extract | T07 | 119 test; TC06 khi MySQL tắt | PASS |
| T09 | Nghiên cứu Python Script (E13) | Hải | feature/extract | — | `docs/e13_python_script.md` | PASS |
| T10 | Nghiên cứu Apache NiFi (T15) | Dũng | develop | — | `docs/t15_apache_nifi.md` | PASS |
| T11 | Nghiên cứu AWS Glue (L15) | Hùng | feature/load | — | `docs/l15_aws_glue.md` | PASS |
| T12 | So sánh 3 công cụ (C07), báo cáo kiểm thử, hợp đồng v1.1 | Dũng | develop | T09–T11 | `docs/c07_so_sanh_cong_cu.md`, `docs/test-report.md` | PASS |
| T13 | Báo cáo cuối Word + PDF | Cả nhóm | — | T01–T12 | Nộp trước 20h 07/12/2026 | Đang làm |

Trạng thái dùng: Chưa làm / Đang làm / PASS / PARTIAL / FAIL / BLOCKED

## Cổng duyệt
- [x] Phân công công bằng, độ khó cân bằng
- [x] Mỗi task có cách kiểm tra
