-- Optional shortcut: the 13 valid rows from expenses.csv.
-- Use it only if your own seed_db.py is not working yet.
INSERT INTO expenses (id, employee, category, amount, status) VALUES
    (1, 'Asha Raman', 'TRAVEL', 4200, 'PENDING'),
    (2, 'Brian Cole', 'MEALS', 850.5, 'PENDING'),
    (3, 'Chitra Devi', 'EQUIPMENT', 5000, 'PENDING'),
    (4, 'Dev Patel', 'TRAINING', 10000, 'PENDING'),
    (5, 'Elena Ruiz', 'TRAVEL', 52000, 'PENDING'),
    (6, 'Farid Khan', 'EQUIPMENT', 4999.99, 'PENDING'),
    (7, NULL, 'MEALS', 1200, 'PENDING'),
    (8, 'Gita Menon', 'TRAINING', 50000, 'PENDING'),
    (11, 'Jon Park', 'EQUIPMENT', 75000, 'PENDING'),
    (12, 'Kavya Nair', 'MEALS', 300, 'PENDING'),
    (13, 'Liam Chen', 'TRAINING', 9999.99, 'PENDING'),
    (14, 'Maya Iyer', 'TRAVEL', 15000, 'PENDING'),
    (15, 'Noah Fox', 'EQUIPMENT', 12000, 'PENDING');
