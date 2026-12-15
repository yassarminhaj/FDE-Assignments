import psycopg

from database import get_connection


def get_all_expenses() -> list[dict]:
    """Return all expenses as a list of dicts, ordered by id."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, employee, category, amount, status FROM expenses ORDER BY id"
            )
            return cur.fetchall()


def get_expense(expense_id: int) -> dict | None:
    """Return a single expense by ID, or None if not found."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, employee, category, amount, status FROM expenses WHERE id = %s",
                (expense_id,)
            )
            return cur.fetchone()


def add_expense(expense: dict) -> dict | None:
    """Add a new expense and return it, or None if an expense with that id already exists."""
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO expenses (id, employee, category, amount, status) "
                    "VALUES (%s, %s, %s, %s, %s) RETURNING *",
                    (expense["id"], expense["employee"], expense["category"],
                     expense["amount"], expense["status"]),
                )
                return cur.fetchone()
    except psycopg.errors.UniqueViolation:
        return None


def delete_expense(expense_id: int) -> bool:
    """Delete an expense by ID and return True if a row was deleted, else False."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM expenses WHERE id = %s", (expense_id,))
            return cur.rowcount > 0