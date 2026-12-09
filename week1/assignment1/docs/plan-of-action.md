# Plan of Action: Student Enrollment API

## Status legend

- `[ ]` Not started
- `[X]` Implemented and completed
- `[✔]` Tested and confirmed passing (tests run with `pytest -v`)

Tests are added to `tests/test_enrollments.py` before or alongside each step.
Run them from the `assignment1` folder.

## Setup

- [X] **Step 1: Confirm dependencies**
  - Check that `requirements.txt` at the repository root (`../../requirements.txt`) includes FastAPI, Pydantic, pytest, and httpx.
  - Do not add a requirements file inside `assignment1`.

- [✔] **Step 2: Migrate the sample CSV**
  - Replace sample IDs 101, 102, and 103 with UUIDv1 IDs encoded as 22-character unpadded URL-safe Base64.
  - Keep the header row.

- [✔] **Step 3: Test fixture**
  - Each test runs against a fresh copy of the CSV in a temporary directory.
  - Tests never modify `data/enrollments.csv`.

## Build

- [✔] **Step 4: Storage helpers and ID generator** (`app/enrollment_service.py`)
  - Read all rows and write all rows with `csv.DictReader` and `csv.DictWriter`.
  - Always write the header, including when no rows remain.
  - Generate UUIDv1 IDs and regenerate on collision.
  - Tests: reading the sample file; writing and re-reading; header preserved after deleting the last row; ID format and uniqueness.

- [✔] **Step 5: Read operations** (`app/enrollment_service.py`)
  - List with optional `course`, `status`, and `search` filters, combined with AND.
  - Get by ID.
  - Tests: list all; each filter alone; filters combined; search is case-insensitive partial; get existing ID; get missing ID.

- [✔] **Step 6: Write operations** (`app/enrollment_service.py`)
  - Create, replace, patch, and delete. Each one writes to CSV before returning.
  - Tests: each operation persists to the CSV; delete removes the row permanently.

- [✔] **Step 7: Pydantic schemas** (`app/main.py`)
  - Create: `student_name`, `email`, `course`, `fee_paid`. No `status`.
  - Replace: all editable fields, including `status`.
  - Patch: all fields optional.
  - Field-level checks: non-empty name of at most 100 characters, valid email format of at most 254 characters, non-negative integer `fee_paid`.
  - Each schema rejects any field it does not define, such as a misspelled name or `enrollment_id`.
  - Tests: valid and invalid payloads for each schema.

- [✔] **Step 8: Routes** (`app/main.py`)
  - `GET /enrollments`, `GET /enrollments/{enrollment_id}`, `POST`, `PUT`, `PATCH`, `DELETE`.
  - Success codes: 201 for create, 200 for replace and patch, 204 for delete.
  - `GET /enrollments` returns `{count, items, message}`; an empty result is 200 with a "no records" message (rule 12).
  - Every error returns `{detail, errors}`: a readable sentence plus the fields involved (rule 13).
  - Tests: each route through FastAPI's test client, checking status code and body.

## Business rules

- [✔] **Step 9: Service rules** (`app/enrollment_service.py`)
  - Email unique, case-insensitive, across existing enrollments → 409 on POST, PUT, PATCH.
  - Course must be Python, Playwright, or FastAPI; `fee_paid` must not exceed that course's fee → 422.
  - Status must be `Active`, `Completed`, or `Cancelled` → 422.
  - Status never changes automatically; only an explicit `status` in PUT or PATCH changes it.
  - `Completed` requires the full fee: any request whose result is `Completed` with a partial fee → 422
    (setting `Completed` with a partial fee, or lowering the fee / changing course on a `Completed` enrollment).
  - `Active` with the full fee is allowed (paid, not yet marked `Completed`).
  - `Cancelled` is not affected by fee changes.
  - `Cancelled` is terminal: it cannot move back to `Active` or `Completed` → 422.
  - New enrollment always starts `Active`, even when created with the full fee.
  - PATCH that changes the course revalidates `fee_paid` (supplied or stored) against the new course's fee → 422 if it exceeds.

- [✔] **Step 10: Rule tests** (`tests/test_enrollments.py`)
  - One test per rule in Step 9, checking the error code it returns.

## Verification

- [ ] **Step 11: Full run**
  - Run `pytest -v` and confirm every test passes.
  - Start the app and check the endpoints in `/docs` manually.
