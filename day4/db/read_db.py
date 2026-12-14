# query invoice table from fde_db database

try:
    from connect import conn
except ImportError:
    from connect import conn


def read_invoice_table():
    """Read the invoice table from the fde_db database."""
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM invoices;")
        return cur.fetchall()


# Given an invoice ID, return the invoice details
def read_invoice_by_id(invoice_id):
    """Read the invoice table from the fde_db database."""
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM invoices WHERE invoice_id = %s;", (invoice_id,))
        return cur.fetchone()


for row in read_invoice_table():
    print(row)
