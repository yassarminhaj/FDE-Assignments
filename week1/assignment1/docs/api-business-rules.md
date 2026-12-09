# API and Business Rules

This document is the source of truth for implementing the Student Enrollment
API. Requirements explicitly stated by the project owner are listed as
requirements. Items that still need a decision are called out rather than
assumed.

## Purpose and boundaries

- Build a FastAPI application to read and manage student enrollment records.
- Use JSON for HTTP request and response bodies.
- Use the specified CSV file (`data/enrollments.csv`) for persistent records.
- Use Python's built-in `csv` module (`DictReader` and `DictWriter`).
- Do not use a database, pandas, or an in-memory list as the only data store.
- Expose interactive Swagger documentation through FastAPI's `/docs` page.

## Data format

The existing `data/enrollments.csv` uses these columns:

```text
enrollment_id,student_name,email,course,fee_paid,status
```

The CSV header must remain present even when no enrollment rows remain.

The sample rows in `data/enrollments.csv` use UUIDv1-based IDs (see rule 10).
They replaced the original placeholder IDs `101`, `102`, and `103`.

## Planned API operations

1. `GET /enrollments`
   Return all enrollments. Optional query parameters:
   - `course` — filter by course name.
   - `status` — filter by enrollment status.
   - `search` — partial, case-insensitive match against `student_name`.

   Multiple filters must be combined using AND logic.

   Example: `GET /enrollments?course=FastAPI&status=Active`

   The response is `200 OK` with an object, not a bare list (see rule 12):

   ```json
   {
     "count": 1,
     "items": [{ "enrollment_id": "...", "student_name": "Ravi", "...": "..." }],
     "message": "1 enrollment found"
   }
   ```

2. `GET /enrollments/{enrollment_id}`
   Return the enrollment with the specified ID, or `404 Not Found` if it does
   not exist.

3. `POST /enrollments`
   Create an enrollment and save it to `data/enrollments.csv`. The body must
   contain `student_name`, `email`, `course`, and `fee_paid`. The API generates
   `enrollment_id` and sets `status` to `Active`; a body that includes either
   field is rejected (rule 11).

   Example body:

   ```json
   {
     "student_name": "Divya",
     "email": "divya@example.com",
     "course": "FastAPI",
     "fee_paid": 5000
   }
   ```

   Return `201 Created` with the complete new record, or `409 Conflict` if the
   email is already in use.

4. `PUT /enrollments/{enrollment_id}`
   Replace all editable fields of an enrollment. The body must contain
   `student_name`, `email`, `course`, `fee_paid`, and `status`. Preserve the ID
   from the URL; a body that includes `enrollment_id` is rejected (rule 11).
   Return `200 OK`, or `404 Not Found` if the ID does not exist, or
   `409 Conflict` if the email belongs to another enrollment.

   Example body:

   ```json
   {
     "student_name": "Divya R",
     "email": "divya@example.com",
     "course": "FastAPI",
     "fee_paid": 10000,
     "status": "Completed"
   }
   ```

5. `PATCH /enrollments/{enrollment_id}`
   Update only fields supplied in the body; leave unspecified fields unchanged.
   Use PATCH for status-only changes, such as moving an enrollment to
   `Cancelled`.
   If `course` changes, validate `fee_paid`—whether supplied or already
   stored—against the new course's total fee. Return `200 OK`, or
   `404 Not Found` if the ID does not exist, or `409 Conflict` if the email
   belongs to another enrollment.

   Example body:

   ```json
   {
     "fee_paid": 10000,
     "status": "Completed"
   }
   ```

6. `DELETE /enrollments/{enrollment_id}`
   Permanently delete the enrollment row from `data/enrollments.csv`. Return
   `204 No Content`, or `404 Not Found` if the ID does not exist.

All request and response bodies use JSON. Routes should return meaningful
HTTP error responses for invalid requests and business-rule violations.

## Validation and business rules

Use Pydantic schemas for request validation. Keep HTTP-level schemas and route
handling in `app/main.py`; put enrollment-specific business rules in
`app/enrollment_service.py`. Apply the same applicable field constraints
consistently when creating or updating records.

The existing CSV has a `fee_paid` column. Validate it against the selected
course's total fee and apply the completion rule below.

1. `student_name` cannot be empty and can be at most 100 characters.
2. `email` must have a valid email format, be at most 254 characters, and be
   unique, case-insensitively, among existing enrollments.
3. `course` must be one of:
   - Python (total fee: 12000)
   - Playwright (total fee: 15000)
   - FastAPI (total fee: 10000)
4. `fee_paid` must be a non-negative integer and must not exceed the total fee
   for the selected course as listed in rule 3.
5. `status` in API inputs and CSV records must be one of `Active`, `Completed`,
   or `Cancelled`; reject any other value. The statuses mean:
   - `Active` — the student has registered; the enrollment has not yet been
     marked `Completed`. `fee_paid` may be anything from 0 up to the full fee.
   - `Completed` — the student has paid the full course fee and a user has
     marked the enrollment `Completed`; this does not mean the student has
     completed the course.
   - `Cancelled` — the enrollment was cancelled and the student received a
     refund.
6. A new enrollment always starts with `status = Active`, even if its
   `fee_paid` already equals the full course fee.
7. The status never changes automatically; only a `PUT` or `PATCH` that sets
   `status` changes it. To mark an enrollment `Completed`, the client calls
   the API with `status = Completed`.
   - An enrollment can be `Completed` only while `fee_paid` equals the full
     course fee. Any request whose result would be a `Completed` enrollment
     with less than the full fee is rejected with `422 Unprocessable Entity`.
     This covers setting `status = Completed` with a partial fee, and lowering
     `fee_paid` (or changing `course`) on a `Completed` enrollment without also
     changing its status.
   - `Cancelled` is not affected by fee changes.
8. An `Active` or `Completed` enrollment may be changed to `Cancelled`. A
   `Cancelled` enrollment cannot be changed back to `Active` or `Completed`.
9. Deleting an enrollment permanently removes its row from the CSV.
10. The API generates each enrollment ID with UUIDv1; clients do not provide
   IDs. Every existing row in the CSV, including the sample rows, must be given
   a UUIDv1-based ID when the storage layer is implemented. Encode it as a 22-character, unpadded URL-safe Base64 string and treat
   it as an opaque string. Check it against current CSV records and generate
   another if it is already present. UUID generation does not depend on CSV
   rows, so deleting a row does not affect future ID generation. Do not use a
   separate counter or ID-history CSV; UUIDv1 makes accidental duplicates
   extremely unlikely. Its timestamp and node information are accepted for
   this project; Base64 encoding does not conceal them.
11. A `POST` body may contain only `student_name`, `email`, `course`, and
    `fee_paid`; a `PUT` or `PATCH` body may also contain `status`. Any other
    field is rejected with `422 Unprocessable Entity`, and the error names the
    field; it is never silently ignored. This covers misspelled names, such as
    `Status`, and fields the API sets itself, such as `enrollment_id`.
12. `GET /enrollments` returns `count`, `items`, and `message`. When nothing
    matches, it still returns `200 OK`, with `count` 0, an empty `items` list,
    and a `message` saying so: `No enrollments match the filters` when any
    filter was given, otherwise `No enrollments found`. When there are
    matches, `message` is `N enrollment(s) found`. An empty result is not an
    error, so it is never `404`; `404` is only for a specific enrollment ID
    that does not exist.
13. Every error response (`404`, `405`, `409`, `422`, `500`) has the same
    shape: `detail`, one readable sentence, and `errors`, a list of
    `{field, message}` for the fields involved (empty when no field is to
    blame). `field` is `body` when the request body as a whole is wrong
    (missing or not valid JSON). Business-rule errors name their field too.
    Submitted values are never echoed back in an error.

    ```json
    {
      "detail": "2 problems with the request: email must be a valid email address; fee_paid must be a whole number",
      "errors": [
        { "field": "email", "message": "must be a valid email address" },
        { "field": "fee_paid", "message": "must be a whole number" }
      ]
    }
    ```

## Persistence requirements

- After each successful `POST`, `PUT`, `PATCH`, or `DELETE`, persist the
  updated records to CSV before reporting success.
- Preserve the CSV headers when writing records, including after deleting the
  last remaining enrollment.
- A successful delete removes the enrollment row permanently.

## Error responses

- Return `404 Not Found` when a requested enrollment ID does not exist.
- Return `409 Conflict` when an email is already in use by another enrollment
  during `POST`, `PUT`, or `PATCH`.
- Return `422 Unprocessable Entity` for request validation errors and business
  rule violations, including invalid course, fee, or status values.
- Return `500 Internal Server Error` for CSV storage failures.
- Use the error shape in rule 13 for every error: a readable `detail`
  sentence and an `errors` list naming the fields involved.