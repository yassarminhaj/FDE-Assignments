import psycopg

from database import get_connection

_UNSET = object()

# This function retrieves all invoices from the database.
def get_all_invoices():
    with get_connection() as conn:
        with conn.cursor() as cur:
            # to_char returns the date as DD-MM-YYYY, the same format the API accepts on write.
            cur.execute(
                "SELECT invoice_id, amount, to_char(date, 'DD-MM-YYYY') AS date, status, product "
                "FROM invoices"
            )
            invoices = cur.fetchall()
            return invoices 

# This function inserts a new invoice into the database.
def add_invoice(invoice):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO invoices (invoice_id, amount, date, status, product) VALUES (%s, %s, %s, %s, %s)",
                (invoice.invoice_id, invoice.amount, invoice.date, invoice.status, invoice.product)
            )
            conn.commit()

# This function updates specific fields based on invoice_id
def update_invoice(
    invoice_id,
    amount=_UNSET,
    date=_UNSET,
    status=_UNSET,
    product=_UNSET,
    updates=_UNSET,
    **extra_fields,
):
    """Update only the supplied invoice fields."""
    updated_fields = {}

    # Accept a mapping as the second positional argument or in a named mapping.
    if isinstance(amount, dict):
        updated_fields.update(amount)
        amount = _UNSET
    if isinstance(updates, dict):
        updated_fields.update(updates)
    for mapping_name in ("updated_data", "fields"):
        mapping = extra_fields.pop(mapping_name, None)
        if isinstance(mapping, dict):
            updated_fields.update(mapping)

    for field_name, value in (
        ("amount", amount),
        ("date", date),
        ("status", status),
        ("product", product),
    ):
        if value is not _UNSET:
            updated_fields[field_name] = value

    updated_fields.update(extra_fields)

    allowed_fields = {"amount", "date", "status", "product"}
    fields_to_update = {
        field_name: value
        for field_name, value in updated_fields.items()
        if field_name in allowed_fields
    }

    if not fields_to_update:
        return False

    set_clause = ", ".join(
        f"{field_name} = %s" for field_name in fields_to_update
    )
    values = list(fields_to_update.values())
    values.append(invoice_id)

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"UPDATE invoices SET {set_clause} WHERE invoice_id = %s",
                tuple(values),
            )
            updated = cur.rowcount > 0
            conn.commit()

    return updated


# This function deletes an invoice based on invoice_id.
def delete_invoice(invoice_id):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM invoices WHERE invoice_id = %s",
                (invoice_id,),
            )
            deleted = cur.rowcount > 0
            conn.commit()
            return deleted