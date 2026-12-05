-- Script khởi tạo CSDL đích cho module Load (L01-L04, L13)
-- Căn cứ: docs/data_contract.md v1.0 (mục 6)
-- Thiết kế idempotent: chạy lại nhiều lần không gây lỗi.

CREATE DATABASE IF NOT EXISTS etl_reporting
    CHARACTER SET utf8mb4;

USE etl_reporting;

CREATE TABLE IF NOT EXISTS etl_reporting.students (
    student_id CHAR(6) NOT NULL,
    full_name VARCHAR(120) NOT NULL,
    class_code VARCHAR(20) NOT NULL,
    PRIMARY KEY (student_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS etl_reporting.payments (
    payment_id CHAR(5) NOT NULL,
    student_id CHAR(6) NOT NULL,
    paid_on DATE NOT NULL,
    amount_vnd DECIMAL(12,0) NOT NULL,
    PRIMARY KEY (payment_id),
    CONSTRAINT fk_payments_student
        FOREIGN KEY (student_id)
        REFERENCES etl_reporting.students (student_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE OR REPLACE VIEW etl_reporting.v_student_payment_summary AS
SELECT
    s.student_id,
    s.full_name,
    s.class_code,
    COUNT(p.payment_id) AS payment_count,
    COALESCE(SUM(p.amount_vnd), 0) AS total_amount_vnd
FROM etl_reporting.students AS s
LEFT JOIN etl_reporting.payments AS p
    ON p.student_id = s.student_id
GROUP BY
    s.student_id,
    s.full_name,
    s.class_code;
