INSERT INTO finance_src.payments
    (source_row_id, payment_id, student_code, paid_on_raw, amount_raw)
WITH RECURSIVE sample_numbers AS (
    SELECT 1 AS n
    UNION ALL
    SELECT n + 1 FROM sample_numbers WHERE n < 30
)
SELECT n,
       CONCAT('P', LPAD(n, 4, '0')),
       CASE WHEN n <= 2 THEN 'SV0001'
            ELSE CONCAT('SV', LPAD(2 + MOD(n - 3, 19), 4, '0'))
       END,
       CASE WHEN n = 1 THEN '01/02/2026' ELSE '2026-02-02' END,
       CASE WHEN n = 1 THEN '1500000' ELSE '500000' END
FROM sample_numbers
UNION ALL
SELECT 31, 'P0003', 'SV0002', '2026-02-02', '500000'
UNION ALL
SELECT 32, 'P0004', 'SV0003', '2026-02-02', '500000'
UNION ALL
SELECT 33, 'P0031', 'SV0002', '31/02/2026', '500000'
UNION ALL
SELECT 34, 'P0032', 'SV0003', '2026-02-02', '-1000'
UNION ALL
SELECT 35, 'P0033', 'SV9999', '2026-02-02', '500000';