# Nhật ký tiến độ

> Dự án: ETL Student Integration (Topic 02). Trạng thái: PASS / PARTIAL / FAIL / BLOCKED. "local" = máy Dũng (Windows, Python 3.14.5, MySQL 8.4.13); "cloud" = môi trường kiểm tra chéo của Claude (Python 3.13, MySQL 8.0).

| Ngày | Bước | Việc | Minh chứng | Trạng thái | Chưa xác minh | Bước tiếp theo |
|---|---|---|---|---|---|---|
| 03/12/2026 | 1–3 | Dựng repo, nhánh `main`/`develop`/`feature/*` (GIT-07–GIT-11); DOC-01 Extract v1.0; thêm 6 mẫu AI SDLC | commit `d946540` trên develop | PASS | — | Viết intent, data contract |
| 03/12/2026 | 1 | Nháp `intent.md`; rà mục Transform của contract (8 nhóm quyết định) | `docs/intent.md` (nháp), `docs/reviews/transform_contract_review.md` | PARTIAL | Nhóm chưa duyệt | Chốt quyết định Transform |
| 03–04/12/2026 | 5 | Review Extract lần 1, 2 (Hải) `feature/extract` @`24f17bf` | `extract_review.md`, `extract_review_v2.md` | PARTIAL | Thiếu CLI/TC06, E13, lỗi `pytest -q` | Giao Hải đợt 2 |
| 05/12/2026 | 3 | Chốt môi trường: Python 3.14; cài MySQL 8.4.13 (service MySQL84, port 3306) | Ảnh máy Dũng | PASS | — | Chạy Extract thật |
| 05/12/2026 | 5 | Chạy Extract `24f17bf` với MySQL thật | local: 25 SV / 35 TT, JSONL; thiếu CSV dừng đúng | PASS | — | Viết Transform |
| 05/12/2026 | 3 | Kiến trúc ETL nhóm (nháp 0.1) | `docs/architecture.md` | PARTIAL | Nhóm chưa duyệt các điểm [Đề xuất] | Chốt cùng contract v1.1 |
| 05/12/2026 | 5 | Transform T03–T14 (Dũng) lên develop | `81892b3`, merge `d100588`; local 79 passed; mẫu 21/30/9 | PASS | TC02 với Extract thật (xong 05/12 13:29) | Load GĐ1, Extract đợt 3 |
| 05/12/2026 | 4 | Giao Load GĐ1 cho Hùng (SQL đích, tài khoản ghi, L15 Glue) | `docs/tasks/giao_viec_hung_load.md` | PASS | — | Hùng làm |
| 05/12/2026 | 5–6 | Nghiệm thu Load GĐ1 `4666183` | `load_review_gd1.md`; local MySQL 8.4.13: script chạy 2 lần, view 2/2000000 và 0/0, FK 1452, quyền chỉ S/I/U, DELETE 1142 | PASS | — | Merge `e905696`; Hùng sửa S1, S2 |
| 05/12/2026 | 4 | Giao Extract đợt 3 cho Hải (H1–H5, H7) | `docs/tasks/giao_viec_hai_extract_dot3.md` | PASS | — | Hải làm |
| 05/12/2026 | 5–6 | Nghiệm thu Extract đợt 3 `3f90eda` | `extract_review_v3.md`; local 91 passed; nguồn 35/33; read-only; E→T 21/30/9 | PASS | — | Merge `79a05c5` |
| 05/12/2026 | 2 | Chốt TC03/TC05 theo dữ liệu mẫu: SV0001 9.700.000; P0001 → 8.600.000 thì 9.800.000 | Quyết định của Dũng | PASS | Chưa ghi vào contract | Đưa vào contract v1.1 |
| 05/12/2026 | 4 | Giao Load GĐ2 cho Hùng (`load.py`, G4–G9) | `docs/tasks/giao_viec_hung_load_gd2.md` | PASS | — | Hùng làm |
| 05/12/2026 | 5–6 | Nghiệm thu Load GĐ2 `efb064f` | `load_review_gd2.md`; local: 108 passed; TC07 0/0; TC01 51/0/0; TC03 9.700.000; TC04 0/0/51; TC05 0/1/50 | PASS | `COMMIT_UNKNOWN` chỉ mock | Merge `4f04efe`; giao H6 |
| 05/12/2026 | 4 | Giao H6 (CLI, `summary.json`, TC06) cho Hải | `docs/tasks/giao_viec_hai_h6_cli.md` | PASS | — | Hải làm |
| 06/12/2026 | 5–6 | Nghiệm thu H6 CLI `6829c25` | `extract_review_h6.md`; local: 119 passed; TC01 21/30/9 51/0/0; TC03; TC04 0/0/51; TC05 0/1/50; TC06 FAILED/extract | PASS | Ảnh Workbench của Hải | Merge `3fa6efa` |
| 06/12/2026 | 6 | Tổng hợp kết quả kiểm thử TC01–TC07 | `docs/test-report.md` | PASS | — | T15, C07, contract v1.1, báo cáo cuối |
| 06/12/2026 | 6 | Nháp T15 NiFi, C07 so sánh 3 công cụ, data_contract v1.1, chương lý thuyết ETL | docs/t15_apache_nifi.md, docs/c07_so_sanh_cong_cu.md, docs/data_contract.md, docs/ly_thuyet_etl.md | PARTIAL | Nhóm chưa duyệt; UPSERT MySQL của NiFi chưa chạy thử | Nhóm duyệt contract v1.1 → Approved; viết báo cáo cuối |
| 06/12/2026 | 5–6 | Nghiệm thu S1 (kiểm CSV trước khi nối MySQL) `3fcf882` | `extract_review_s1.md`; cloud + local: 119 passed, TC06 FAILED/extract exit 1 | PASS | 6 ảnh của Hải (S2) | Merge `af4d143`; hoàn thiện báo cáo |
