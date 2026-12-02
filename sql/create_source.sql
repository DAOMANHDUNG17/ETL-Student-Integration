CREATE DATABASE IF NOT EXISTS finance_src
    CHARACTER SET utf8mb4;

CREATE TABLE IF NOT EXISTS finance_src.payments (
    source_row_id INT NOT NULL PRIMARY KEY,
    payment_id VARCHAR(40) NOT NULL,
    student_code VARCHAR(40) NOT NULL,
    paid_on_raw VARCHAR(40) NOT NULL,
    amount_raw VARCHAR(40) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;