import json
from pathlib import Path

from database import get_connection

JSON_PATH = Path(__file__).parent / "data" / "expenses.json"

INSERT_SQL = """
    INSERT INTO expenses (id, employee, category, amount, status)
    VALUES (%s, %s, %s, %s, %s)
"""


def seed_expenses():
    """Replace the contents of the expenses table with the records in expenses.json."""
    with open(JSON_PATH, encoding="utf-8") as f:
        records = json.load(f)

    rows = [
        (r["id"], r["employee"], r["category"], r["amount"], r["status"])
        for r in records
    ]

    # The connection context manager commits on success and rolls back on error,
    # so the clear + insert happens atomically and re-running never duplicates rows.
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM expenses")
            cur.executemany(INSERT_SQL, rows)

    print(f"Seeded {len(rows)} expenses")


if __name__ == "__main__":
    seed_expenses()
