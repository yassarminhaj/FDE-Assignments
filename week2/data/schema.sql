CREATE TABLE expenses (
    id        INTEGER PRIMARY KEY,
    employee  VARCHAR(100),
    category  VARCHAR(30) NOT NULL,
    amount    NUMERIC(12, 2) NOT NULL CHECK (amount > 0),
    status    VARCHAR(30) NOT NULL DEFAULT 'PENDING'
);
