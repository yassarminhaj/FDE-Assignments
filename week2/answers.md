# Answers

## 1. Row 7 has no employee. Pydantic accepts it and the service marks it INVALID. Why is that split?

Pydantic checks the shape of the data: types, required fields, and ranges. `employee` is optional there (`str | None = None`), so a missing name is still a well-formed expense.

Whether a claim with no employee is acceptable is a business rule, so it belongs in `services.determine_approval`. That rule can change without touching the data model. It also lets a bad row come back labelled INVALID. Rejecting it at the form stage would make the whole request fail.

## 2. If the company moved from PostgreSQL to another database next month, which files change and which stay the same?

**Changes**
- `database.py`: holds the driver and connection (`psycopg`).
- `repository.py`: only where the SQL or placeholders are Postgres-specific, such as `%s` and `RETURNING *`.
- `seed_db.py`: changes the same way as the repository.
- `.env`: new connection string.
- `data/schema.sql`: if the types differ.

**Stays the same**
- `main.py`
- `services.py`
- `models.py`

They never touch SQL, so the repository layer is the only thing that has to adapt.

## 3. Why `WHERE id = %s` with a tuple instead of an f-string?

The tuple makes the driver send the value separately from the SQL text, so the value can never be read as SQL.

An f-string puts user input directly into the query. An input like `1; DROP TABLE expenses` then becomes part of the command, which is SQL injection. The driver also handles quoting and types for you.
