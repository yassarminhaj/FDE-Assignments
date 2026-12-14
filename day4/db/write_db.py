# write to the invoices table in the fde_db database

try:
    from .connect import conn
except ImportError:
    from connect import conn


def write_invoice_table():
    """Insert a sample row into the invoices table in the fde_db database."""
    with conn.cursor() as cur:
        cur.execute(
            """INSERT INTO invoices (invoice_id, vendor, amount, status, approval)
            VALUES (%s, %s, %s, %s, %s);""",
            ("INV-102", "ABC Ltd", 85000.00, "PENDING", "MANAGER_REVIEW"),
        )
    conn.commit()

    return "Invoice table updated successfully."


if __name__ == "__main__":
    print(write_invoice_table())
