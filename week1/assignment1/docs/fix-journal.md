# Fix Journal

Fixes found in code reviews: 1–6 in the review after Step 4, 7 onward in the
review after Step 10. They are handled one at a time, in order. Each entry
records the problem, the fix, and how it was verified.

Status: `[ ]` open · `[X]` fixed · `[✔]` fixed and tests pass

## 1. Atomic CSV writes `[✔]`
**Problem:** `write_all` truncates the CSV and then rewrites it. A crash or
error partway through leaves a partial or empty file and loses records.
**Fix:** `write_all` writes to a temp file in the same folder, then swaps it
in with `os.replace`. On any error the temp file is deleted and the original
CSV is untouched.
**Verified:** `test_failed_write_leaves_csv_intact` forces a mid-write error
and checks the CSV is unchanged and no `.tmp` file is left. `pytest -v`:
10 passed.

## 2. Storage failures must become 500 `[✔]`
**Problem:** A missing or locked file, or a non-integer `fee_paid`, raises a
raw exception. The rules doc requires `500 Internal Server Error` for CSV
storage failures.
**Fix:** Added `StorageError` in `enrollment_service.py`. `read_all` raises it
for an unreadable file, a wrong header, or a bad `fee_paid` (the message gives
the CSV line). `write_all` raises it for any OS error, including creating the
temp file, and leaves the CSV unchanged.
**Verified:** 4 tests: missing file, bad fee, wrong header, locked file on
write. `pytest -v`: 14 passed.
**Follow-up (done):** `app/main.py` has an exception handler, `_storage_error`,
that turns `StorageError` into `500` with a generic `detail`;
`test_route_storage_failure_returns_500_without_internals` covers it. Fix 10
adds logging of the cause on the server.

## 3. `write_all` rejects extra keys `[✔]` closed, no change needed
**Problem:** `DictWriter` uses `extrasaction="raise"`, so a row dict with any
key outside `FIELDNAMES` makes the write fail.
**Decision:** Not a real risk. Request data is validated by Pydantic, and
`read_all` checks the CSV header (fix 2), so outside data cannot add keys.
Only a bug in our own code could, and `DictWriter` already raises on it, fix 1
keeps the file safe, and tests would catch it. No code change.

## 4. `generate_id` must check current IDs `[✔]` closed, no change needed
**Problem:** Callers must pass the IDs from the same `read_all()` they write
back, or the collision check runs against stale data.
**Decision:** Not a bug, only a usage rule for our own code. UUIDv1 collisions
are practically impossible; the check exists because rule 10 asks for it. The
POST route must generate the ID inside `edit_rows()` (fix 6) from the rows it
is about to save:
`with edit_rows() as rows: new_id = generate_id(r["enrollment_id"] for r in rows)`.
Reviewing this exposed fix 6.

## 5. Sample data breaks rule 7 `[✔]`
**Problem:** Arun (Python, 12000 of 12000) and Meena (Playwright, 15000 of
15000) were `Active`, but rule 7 says a fully paid enrollment is `Completed`.
(The first review missed Meena.)
**Fix:** Deliberate one-time data correction, approved by the owner: both rows
set to `Completed` in `data/enrollments.csv`. Updated
`test_read_all_returns_sample_rows` to expect Arun as `Completed`.
**Verified:** New `test_sample_csv_follows_business_rules` reads the real CSV
(read-only) and checks rules 1–5 and 7 on every row. Run against the old data
it fails ("rule 7: Arun should be Completed"); against the corrected data it
passes. `pytest -v`: 18 passed.
**Follow-up (done):** The test now takes the course fees and statuses from
`COURSE_FEES` and `STATUSES` in `enrollment_service.py`, and
`test_service_constants_match_rules_doc` pins them to the rules doc.
**Later rule change:** Since the 2026-12-08 change "New enrollments always
start Active; Completed is set by the user" (see the change log), `Active` with
the full fee is allowed, so the original rows would no longer break rule 7.
The corrected rows stay `Completed`, which the current rules also allow, and
for rule 7 the test now checks only that a `Completed` row has the full fee.

## 6. Concurrent requests overwrite each other `[✔]`
**Problem:** FastAPI runs plain `def` routes in a thread pool. Two write
requests could each read the same rows, and the second save would silently drop
the first one's change while both report success. Also, on Windows,
`os.replace` fails with "Access is denied" if another thread has the CSV open
for reading, so a GET could make someone else's save fail.
**Fix:** One re-entrant lock (`_csv_lock`) in `enrollment_service.py` guards
every read and write. New `edit_rows()` context manager does
read → change → write under the lock and saves only if the block finishes
without an error. All write routes must use it. Protects one server process,
which is how this project runs.
**Verified:** `test_concurrent_edits_do_not_lose_rows` (20 parallel adds),
`test_reads_during_writes_do_not_break_saves` (20 writers + 5 readers),
`test_edit_rows_saves_nothing_on_error`. With the lock disabled, the first two
fail (19 of 20 rows lost; 20 saves fail with "Access is denied"). With it:
`pytest -v`: 17 passed.

## 7. Tests depend on the live data file `[✔]`
**Problem:** The `csv_file` fixture copied `data/enrollments.csv`, and many
tests assume its exact rows (Arun, Meena and Ravi, all `Completed`). That file
is the app's real store, so using the app breaks the suite: one POST of the
rules-doc example made 15 of 142 tests fail. Step 11's manual check in `/docs`
would have done exactly that. `test_sample_csv_follows_business_rules` also
failed on a CSV with no rows, which the rules allow.
**Fix:** The rows the tests expect are frozen in `tests/data/enrollments.csv`,
and `csv_file` copies that file. An autouse fixture points the service at a
missing file in every test, so a test that forgets `csv_file` gets
`StorageError` instead of reaching the real data. The real CSV is now read only
by `test_sample_csv_follows_business_rules`, which checks that every row
follows the rules but no longer requires any rows.
**Verified:** New `test_service_cannot_reach_real_csv_without_fixture` (fails
with the autouse fixture switched off). On a copy of the project, the full
suite passes after a POST of the rules-doc example and again after deleting
every row. `pytest -v`: 153 passed.

## 8. One oversized value makes the CSV unreadable `[✔]`
**Problem:** `student_name` and `email` had no length limit. Python's `csv`
reader rejects fields over 131,072 characters, but the writer does not, so a
POST with a 200,000-character name was saved (`201`), and every request after
it, including `DELETE`, failed with `500` until the CSV was edited by hand.
**Fix:** Rules change approved by the owner (see the change log):
`student_name` at most 100 characters, `email` at most 254. `max_length` on the
`StudentName` and `Email` types enforces this in all three request schemas
(`422`), and Swagger now shows the limits.
**Verified:** Too-long values in `INVALID_FIELD_VALUES` (create, replace,
patch), `test_name_and_email_at_max_length_are_allowed`, and
`test_api_rules1_2_oversized_text_422`, which repeats the request that broke
the store. With the limits removed, the 6 too-long schema cases and both API
cases fail, and the `unchanged` fixture reports that the oversized row was
saved. With them: `pytest -v`: 153 passed.

## 9. Unknown fields are silently ignored `[✔]`
**Problem:** The request schemas used Pydantic's default `extra="ignore"`, which
drops any field they do not define. A `PATCH` with a misspelled field,
`{"Status": "Cancelled"}`, returned `200` and changed nothing, so the client
believed the enrollment was cancelled. `status` in a `POST` and
`enrollment_id` in a `PUT` were dropped the same way.
**Fix:** Rules change approved by the owner (see the change log): new rule 11.
`EnrollmentCreate`, `EnrollmentReplace` and `EnrollmentPatch` set
`extra="forbid"`, so any other field is rejected with `422`, and the error
names the field. A client can no longer send a record from `GET` back in a
`PUT` without removing `enrollment_id`.
**Verified:** `test_schemas_reject_unknown_fields` (a misspelled field and
`enrollment_id`, in each schema), `test_create_schema_rejects_status` (replaces
`test_create_schema_has_no_status_field`, which expected `status` to be
dropped), and `test_api_rule11_unknown_field_422`, which repeats the misspelled
`PATCH` and checks nothing was saved. With `extra="forbid"` removed, all 10 of
these cases fail, and the `unchanged` fixture reports that the CSV was written
in each API case. With it: `pytest -v`: 162 passed.

## 10. Storage failures are not logged `[✔]`
**Problem:** The `StorageError` handler returns `500` with a generic `detail`,
which rightly keeps file paths away from clients, but it logged nothing. When
reading or saving the CSV failed, the server console showed only the access
log line ending in `500`, so the cause was lost.
**Fix:** The handler in `app/main.py` logs the request and the error at
`ERROR`, with the traceback and the underlying OS error, on the `app.main`
logger. The client still gets only "Enrollment storage is unavailable".
**Verified:** `test_route_storage_failure_is_logged_with_cause` (a missing CSV
on `GET`, a failed save on `DELETE`) checks for one `ERROR` record that names
the request and carries the `StorageError` and its OS-error cause. With the
logging call removed, both cases fail. Under `uvicorn app.main:app`, the
message and the full traceback, including the file path, now appear in the
server console. `pytest -v`: 164 passed.
