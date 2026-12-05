# ETL DATA CONTRACT

Version: 1.1 (draft)
Status: Proposed for team approval
Previous version: 1.0 (Proposed)

Change log v1.1 is in section 11. When every member agrees,
change Status to: Approved on <date> by Dung, Hai, Hung.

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

Owner: Hai

File: etl/extract.py

Proposed interface:

extract(students_path, source_conn, run_dir)

Return a dictionary containing:

- students: list of raw student dictionaries
- payments: list of raw payment dictionaries

Every record must preserve its source_row_id.
Extract must not normalize or remove business data.
Source connections must be read-only in use.
The source session runs SET SESSION TRANSACTION READ ONLY
with the etl_source_reader account (SELECT only).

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
- ID rule (A2/A3): trim, convert to upper case, allow at most
  one '-' or one space between prefix and digits, then require
  exactly SV + 4 digits or P + 4 digits.
  Example: ' sv-0001 ' -> SV0001. Do not pad zeros: SV01 is rejected.
- Full name: Unicode NFC, collapse repeated spaces, max 120 chars.
- Class code: collapse spaces, upper case, max 20 chars.
- Amount: plain integer only (no separators or currency text).
- Trim required text fields and enforce BA lengths.
- Accept valid YYYY-MM-DD or DD/MM/YYYY dates.
- Dates must be real calendar dates with leading zeros.
- Date year range: 1000 to 9999.
- Future dates are accepted.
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

Rejection codes:

| Code | Meaning |
| --- | --- |
| MISSING_REQUIRED | Required field is empty |
| INVALID_STUDENT_ID | Student ID does not match the ID rule |
| INVALID_PAYMENT_ID | Payment ID does not match the ID rule |
| INVALID_FULL_NAME | Full name longer than 120 chars |
| INVALID_CLASS_CODE | Class code longer than 20 chars |
| INVALID_DATE | Wrong date format or not a real date |
| DATE_OUT_OF_RANGE | Year outside 1000-9999 |
| INVALID_AMOUNT | Amount is not a plain integer |
| AMOUNT_OUT_OF_RANGE | Amount outside 1-999999999999 (0 and negative included) |
| DUPLICATE_IDENTICAL | Later copy of an identical record |
| DUPLICATE_CONFLICT | Same key with different data, all rows rejected |
| STUDENT_NOT_IN_BATCH | Payment student is not valid in this batch |

The source column is students or payments.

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

Owner: Hung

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
- by_table: the same counts per table

Connection: connect_target() reads TARGET_DB_* from .env,
autocommit off. Account etl_target_writer has SELECT,
INSERT and UPDATE only (no DELETE).
Raise CommitUnknownError when the commit outcome is unknown.

Reporting view:

v_student_payment_summary

Use LEFT JOIN to include students without payments.
Use COALESCE for zero payment totals.

## 7. CLI and execution

Entry point: etl/__main__.py

Expected command:

python -m etl run --students data/students.csv

Execution sequence:

1. Generate unique run_id: YYYYMMDD-HHMMSS-<6 hex>, local time.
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

Status values and exit codes:

| Status | Meaning | Exit code |
| --- | --- | --- |
| SUCCESS | Committed, no rejected rows | 0 |
| SUCCESS_WITH_REJECTS | Committed, some rows rejected | 0 |
| FAILED | A stage failed, nothing committed | 1 |
| COMMIT_UNKNOWN | Commit outcome unknown | 3 |

Exit code 2 means invalid command-line arguments (argparse).
failed_stage is extract, transform or load.
error_message must not contain passwords or driver text;
it names the error type and a short safe description.
Counts that were not reached or not confirmed are null.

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

After changing P0001 amount from 8500000 to 8600000:

- Inserted: 0
- Updated: 1
- Unchanged: 50

Test cases (decided by Dung on 05/12, based on sample data):

| TC | Check | Expected |
| --- | --- | --- |
| TC01 | First run, empty target | 51/0/0, SUCCESS_WITH_REJECTS |
| TC02 | Rejected rows | 9 rows (4 students, 5 payments) |
| TC03 | View total | SV0001 = 2 payments, 9700000; SV0021 = 0 payments, 0 |
| TC04 | Second run, same source | 0/0/51 |
| TC05 | P0001 changed to 8600000 | 0/1/50, SV0001 total 9800000 |
| TC06 | Missing CSV | FAILED, failed_stage extract, exit 1 |
| TC07 | Write error inside Load (FK 1452) | Rollback, target unchanged |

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

## 11. Change log

| Version | Date | Change |
| --- | --- | --- |
| 1.0 | 01/12/2026 | First proposal (commit 69de133) |
| 1.1 | 05/12/2026 | Owners named. ID rule A2/A3. Name, class, amount and date rules. Full rejection code list. Load connection, account and by_table. run_id format, exit codes, safe error_message, null counts. TC01-TC07 table with TC03/TC05 values based on sample data. All items match code on develop @3fa6efa. |
