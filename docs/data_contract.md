# ETL DATA CONTRACT

Version: 1.0
Status: Proposed for team approval

## 1. Shared environment

- Python: 3.14.5 (64-bit)
- MySQL: 8.4 LTS
- Encoding: UTF-8
- Source database: finance_src
- Target database: etl_reporting
- Local MySQL port: 3306
- Synthetic data only

## 2. CSV source

File: data/students.csv

Required columns:

| Field | Type |
| --- | --- |
| ma_sv | Raw text |
| ho_ten | Raw text |
| lop | Raw text |

Expected sample: 25 records.
The first data row has source_row_id = 2.

## 3. MySQL source

Table: finance_src.payments

| Field | Type |
| --- | --- |
| source_row_id | Unique integer |
| payment_id | Raw text |
| student_code | Raw text |
| paid_on_raw | Raw text |
| amount_raw | Raw text |

Expected sample: 35 records.

## 4. Extract module

Owner: Member 1

File: etl/extract.py

Proposed interface:

extract(students_path, source_conn, run_dir)

Return a dictionary containing:

- students: list of raw student dictionaries
- payments: list of raw payment dictionaries

Every record must preserve its source_row_id.
Extract must not normalize or remove business data.
Source connections must be read-only in use.

Output files:

- extract_students.jsonl
- extract_payments.jsonl

Missing source, invalid CSV header or connection
failure must stop the batch before Load.

## 5. Transform module

Owner: Dung

File: etl/transform.py

Proposed interface:

transform(extracted, run_dir)

Return a dictionary containing:

- students: list of valid student dictionaries
- payments: list of valid payment dictionaries
- rejected: list of rejected record dictionaries

Valid student fields:

| Field | Python type |
| --- | --- |
| student_id | str |
| full_name | str |
| class_code | str |

Valid payment fields:

| Field | Python type |
| --- | --- |
| payment_id | str |
| student_id | str |
| paid_on | datetime.date |
| amount_vnd | int |

Business rules:

- Normalize student IDs to SV0001 format.
- Normalize payment IDs to P0001 format.
- Trim required text fields and enforce BA lengths.
- Accept valid YYYY-MM-DD or DD/MM/YYYY dates.
- Date year range: 1000 to 9999.
- Amount range: 1 to 999999999999 VND.
- Validate fields before duplicate processing.
- Keep earliest source row for identical duplicates.
- Reject all rows in conflicting duplicate groups.
- Payments must reference a valid student in this batch.
- Record one primary rejection reason per rejected row.

Rejected record fields:

- source
- source_row_id
- record_key
- reason_code
- reason_detail

Required rejection codes include:

- DUPLICATE_IDENTICAL
- DUPLICATE_CONFLICT
- STUDENT_NOT_IN_BATCH

Other validation codes must be documented.

Output files:

- valid_students.csv
- valid_payments.csv
- rejected.csv

Dates in CSV output use YYYY-MM-DD.
Amounts use integer VND without separators.

Expected sample result:

- Valid students: 21
- Valid payments: 30
- Rejected records: 9

## 6. Load module

Owner: Member 3

File: etl/load.py

Proposed interface:

load(transformed, target_conn)

Target tables:

students:
- student_id CHAR(6) PRIMARY KEY
- full_name VARCHAR(120)
- class_code VARCHAR(20)

payments:
- payment_id CHAR(5) PRIMARY KEY
- student_id CHAR(6) FOREIGN KEY
- paid_on DATE
- amount_vnd DECIMAL(12,0)

Required fields are NOT NULL.
Both tables use InnoDB and utf8mb4.

Rules:

- Insert new keys.
- Update existing keys with changed business data.
- Keep identical records unchanged.
- Do not delete absent or rejected source records.
- Load students before payments.
- Use one transaction for both tables.
- Roll back on write failure before commit.
- Report COMMIT_UNKNOWN if commit outcome is uncertain.
- Confirm database state before retrying unknown commits.

Return confirmed counts:

- inserted
- updated
- unchanged

Reporting view:

v_student_payment_summary

Use LEFT JOIN to include students without payments.
Use COALESCE for zero payment totals.

## 7. CLI and execution

Entry point: etl/__main__.py

Expected command:

python -m etl run --students data/students.csv

Execution sequence:

1. Generate unique run_id.
2. Create runs/<run_id>/.
3. Extract data.
4. Transform data.
5. Load valid data.
6. Write summary.json.

Use separate source and target connections.
Only one ETL batch should run at a time.
Close connections after execution.

Summary fields must include:

- run_id
- started_at
- finished_at
- status
- extracted_students
- extracted_payments
- valid_students
- valid_payments
- rejected_students
- rejected_payments
- inserted
- updated
- unchanged
- failed_stage
- error_message

Status values:

- SUCCESS
- SUCCESS_WITH_REJECTS
- FAILED
- COMMIT_UNKNOWN

On failed or uncertain commits, do not report
unconfirmed write counts as successful.

## 8. Acceptance criteria

First run on empty target:

- Extracted: 60
- Valid: 51
- Rejected: 9
- Inserted: 51
- Updated: 0
- Unchanged: 0

Second run with same source:

- Inserted: 0
- Updated: 0
- Unchanged: 51

After changing P0001 amount:

- Inserted: 0
- Updated: 1
- Unchanged: 50

All TC01-TC07 cases must be verified.

## 9. Security

- Never commit database passwords.
- Keep real credentials in local .env files.
- Never commit .venv or runs directories.
- Use synthetic student and payment data.
- Separate source read and target write accounts.

## 10. Collaboration rules

- Do not change this contract without team agreement.
- Each member implements and tests their own module.
- Feature branches merge into develop after review.
- Merge develop into main after integration testing.