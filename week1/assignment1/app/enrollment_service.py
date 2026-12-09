"""Enrollment business rules and CSV reading/writing logic belong here."""

import base64
import csv
import os
import tempfile
import threading
import uuid
from contextlib import contextmanager
from pathlib import Path

# Location of the persistent CSV store. Tests replace this with a temporary copy.
CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "enrollments.csv"

FIELDNAMES = ["enrollment_id", "student_name", "email", "course", "fee_paid", "status"]


class StorageError(Exception):
    """The CSV store could not be read or written. The API maps this to 500."""


class EnrollmentNotFound(Exception):
    """No enrollment has the requested ID. The API maps this to 404."""


class FieldError(Exception):
    """A rule failed on one field. str() reads as a sentence: "<field> <message>"."""

    def __init__(self, field: str, message: str):
        super().__init__(f"{field} {message}")
        self.field = field
        self.message = message


class DuplicateEmail(FieldError):
    """The email already belongs to another enrollment. The API maps this to 409."""

    def __init__(self):
        super().__init__("email", "is already used by another enrollment")


class RuleViolation(FieldError):
    """The request breaks a business rule. The API maps this to 422."""


# --- Business rules (docs/api-business-rules.md) ----------------------------

COURSE_FEES = {"Python": 12000, "Playwright": 15000, "FastAPI": 10000}  # rule 3
STATUSES = ("Active", "Completed", "Cancelled")  # rule 5


# --- Storage ----------------------------------------------------------------

# Guards every CSV access. FastAPI runs plain `def` routes in a thread pool, so
# without it two requests could each read the same rows and the second save
# would silently drop the first one's change. Reads take it too: on Windows,
# replacing a file that another thread has open fails with "Access is denied".
# Re-entrant so edit_rows can call read_all/write_all while holding it.
# Protects a single server process, which is how this project runs.
_csv_lock = threading.RLock()


def read_all() -> list[dict]:
    """Return every enrollment row from the CSV, with fee_paid as an int.

    Raises StorageError if the file cannot be read or holds malformed data.
    """
    try:
        with _csv_lock, open(CSV_PATH, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames != FIELDNAMES:
                raise StorageError(f"Unexpected CSV header: {reader.fieldnames}")
            rows = list(reader)
    except (OSError, UnicodeDecodeError, csv.Error) as e:
        raise StorageError(f"Could not read enrollments CSV: {e}") from e
    for line, row in enumerate(rows, start=2):
        try:
            row["fee_paid"] = int(row["fee_paid"])
        except (TypeError, ValueError) as e:
            raise StorageError(f"Invalid fee_paid on CSV line {line}: {row['fee_paid']!r}") from e
    return rows


def write_all(rows: list[dict]) -> None:
    """Replace the CSV contents with the given rows. The header is always written.

    Rows go to a temporary file in the same folder, which then replaces the CSV
    in one step, so a failure partway through never leaves a partial file.
    Raises StorageError if the file cannot be written.
    """
    with _csv_lock:
        _write_all_unlocked(rows)


def _write_all_unlocked(rows: list[dict]) -> None:
    try:
        fd, tmp_name = tempfile.mkstemp(dir=CSV_PATH.parent, suffix=".tmp")
    except OSError as e:
        raise StorageError(f"Could not write enrollments CSV: {e}") from e
    try:
        with os.fdopen(fd, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(rows)
        os.replace(tmp_name, CSV_PATH)
    except OSError as e:
        Path(tmp_name).unlink(missing_ok=True)
        raise StorageError(f"Could not write enrollments CSV: {e}") from e
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise


@contextmanager
def edit_rows():
    """Read all rows, let the caller change them, then save them, under one lock.

    Usage:
        with edit_rows() as rows:
            rows.append(new_row)

    The rows are saved only if the block finishes without an error; if it
    raises, nothing is written and the error propagates.
    """
    with _csv_lock:
        rows = read_all()
        yield rows
        write_all(rows)


# --- IDs --------------------------------------------------------------------


def _new_uuid1_id() -> str:
    """A UUIDv1 encoded as 22-character unpadded URL-safe Base64."""
    return base64.urlsafe_b64encode(uuid.uuid1().bytes).rstrip(b"=").decode("ascii")


def generate_id(existing_ids) -> str:
    """Return a new ID not already present in existing_ids, regenerating on collision."""
    existing = set(existing_ids)
    while True:
        new_id = _new_uuid1_id()
        if new_id not in existing:
            return new_id


# --- Read operations --------------------------------------------------------


def list_enrollments(
    course: str | None = None,
    status: str | None = None,
    search: str | None = None,
) -> list[dict]:
    """Return enrollments matching every filter given (AND logic).

    course and status must match exactly; search is a case-insensitive partial
    match against student_name. A filter left as None is not applied.
    """
    rows = read_all()
    if course is not None:
        rows = [r for r in rows if r["course"] == course]
    if status is not None:
        rows = [r for r in rows if r["status"] == status]
    if search is not None:
        needle = search.casefold()
        rows = [r for r in rows if needle in r["student_name"].casefold()]
    return rows


def get_enrollment(enrollment_id: str) -> dict:
    """Return the enrollment with this ID, or raise EnrollmentNotFound."""
    rows = read_all()
    return rows[_index_of(rows, enrollment_id)]


def _index_of(rows: list[dict], enrollment_id: str) -> int:
    """Position of the row with this ID, or raise EnrollmentNotFound."""
    for i, row in enumerate(rows):
        if row["enrollment_id"] == enrollment_id:
            return i
    raise EnrollmentNotFound(enrollment_id)


# --- Write operations -------------------------------------------------------
# Each one runs inside edit_rows(), so the CSV is saved before it returns, and
# nothing is saved if it raises (for example EnrollmentNotFound).

CREATE_FIELDS = ["student_name", "email", "course", "fee_paid"]
EDITABLE_FIELDS = CREATE_FIELDS + ["status"]


def _check_rules(result: dict, current: dict | None, rows: list[dict]) -> None:
    """Raise if `result` (the enrollment as it would be saved) breaks a rule.

    `current` is the stored enrollment being changed, or None on create.
    The whole result is checked, so a PATCH is validated together with the
    fields it leaves unchanged.
    """
    course = result["course"]
    if course not in COURSE_FEES:
        raise RuleViolation("course", f"must be one of: {', '.join(COURSE_FEES)}")
    full_fee = COURSE_FEES[course]
    if result["fee_paid"] > full_fee:
        raise RuleViolation("fee_paid", f"cannot exceed the {course} course fee of {full_fee}")
    status = result["status"]
    if status not in STATUSES:
        raise RuleViolation("status", f"must be one of: {', '.join(STATUSES)}")
    if status == "Completed" and result["fee_paid"] != full_fee:
        raise RuleViolation("status", f"can be Completed only when fee_paid equals the full fee of {full_fee}")
    if current is not None and current["status"] == "Cancelled" and status != "Cancelled":
        raise RuleViolation("status", "cannot change once the enrollment is Cancelled")

    email = result["email"].casefold()
    for row in rows:
        if row["enrollment_id"] != result["enrollment_id"] and row["email"].casefold() == email:
            raise DuplicateEmail()


def create_enrollment(data: dict) -> dict:
    """Add a new enrollment with a generated ID; it always starts Active. Return it."""
    with edit_rows() as rows:
        new_row = {
            "enrollment_id": generate_id(r["enrollment_id"] for r in rows),
            **{field: data[field] for field in CREATE_FIELDS},
            "status": "Active",  # rule 6: even with the full fee
        }
        _check_rules(new_row, None, rows)
        rows.append(new_row)
    return new_row


def replace_enrollment(enrollment_id: str, data: dict) -> dict:
    """Replace every editable field of an enrollment; the ID is kept. Return it."""
    with edit_rows() as rows:
        i = _index_of(rows, enrollment_id)
        updated = {
            "enrollment_id": enrollment_id,
            **{field: data[field] for field in EDITABLE_FIELDS},
        }
        _check_rules(updated, rows[i], rows)
        rows[i] = updated
    return updated


def patch_enrollment(enrollment_id: str, data: dict) -> dict:
    """Change only the editable fields present in data; return the enrollment."""
    with edit_rows() as rows:
        i = _index_of(rows, enrollment_id)
        updated = {**rows[i], **{k: v for k, v in data.items() if k in EDITABLE_FIELDS}}
        _check_rules(updated, rows[i], rows)
        rows[i] = updated
    return updated


def delete_enrollment(enrollment_id: str) -> None:
    """Remove the enrollment's row from the CSV permanently."""
    with edit_rows() as rows:
        del rows[_index_of(rows, enrollment_id)]
