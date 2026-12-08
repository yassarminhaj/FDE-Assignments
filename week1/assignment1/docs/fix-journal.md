# Fix Journal

Fixes found in the code review after Step 4. They are handled one at a time,
in order. Each entry records the problem, the fix, and how it was verified.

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

## 2. Storage failures must become 500 `[✔]` (service layer)
**Problem:** A missing or locked file, or a non-integer `fee_paid`, raises a
raw exception. The rules doc requires `500 Internal Server Error` for CSV
storage failures.
**Fix:** Added `StorageError` in `enrollment_service.py`. `read_all` raises it
for an unreadable file, a wrong header, or a bad `fee_paid` (the message gives
the CSV line). `write_all` raises it for any OS error, including creating the
temp file, and leaves the CSV unchanged.
**Verified:** 4 tests: missing file, bad fee, wrong header, locked file on
write. `pytest -v`: 14 passed.
**Still to do:** When routes are built (`app/main.py`), add an exception
handler that turns `StorageError` into `500` with a `detail` field.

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
**Follow-up:** The test copies the course fees and statuses from the rules doc.
When the business-rules step adds them to `enrollment_service.py`, use those
constants instead.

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
