"""Tests for enrollment API behavior, validation, and business rules belong here."""

import base64
import logging
import re
import shutil
import uuid
from pathlib import Path

import pytest

from app import enrollment_service

# The app's real store. The app changes it in normal use, so tests must not
# depend on its contents; only test_sample_csv_follows_business_rules reads it.
REAL_CSV = Path(__file__).resolve().parent.parent / "data" / "enrollments.csv"
# The fixed rows the tests are written against: Arun, Meena and Ravi.
TEST_DATA_CSV = Path(__file__).resolve().parent / "data" / "enrollments.csv"


@pytest.fixture(autouse=True)
def isolate_from_real_csv(tmp_path, monkeypatch):
    """Point the service at a missing file in every test.

    A test that needs data asks for csv_file. One that forgets gets a
    StorageError instead of reading or writing data/enrollments.csv.
    """
    monkeypatch.setattr(enrollment_service, "CSV_PATH", tmp_path / "missing" / "enrollments.csv")


@pytest.fixture
def csv_file(tmp_path, monkeypatch):
    """Give each test a fresh copy of the test data CSV and point the service at it."""
    copy = tmp_path / "enrollments.csv"
    shutil.copyfile(TEST_DATA_CSV, copy)
    monkeypatch.setattr(enrollment_service, "CSV_PATH", copy)
    return copy


# --- Step 3: test fixture ---------------------------------------------------


def test_fixture_copies_test_data(csv_file):
    assert csv_file not in (TEST_DATA_CSV, REAL_CSV)
    assert csv_file.read_bytes() == TEST_DATA_CSV.read_bytes()


def test_fixture_points_service_at_copy(csv_file):
    assert enrollment_service.CSV_PATH == csv_file


def test_writing_copy_leaves_test_data_untouched(csv_file):
    original = TEST_DATA_CSV.read_bytes()
    csv_file.write_text("enrollment_id,student_name,email,course,fee_paid,status\n")
    assert TEST_DATA_CSV.read_bytes() == original


def test_service_cannot_reach_real_csv_without_fixture():
    assert enrollment_service.CSV_PATH != REAL_CSV
    with pytest.raises(enrollment_service.StorageError):
        enrollment_service.read_all()
    with pytest.raises(enrollment_service.StorageError):
        enrollment_service.write_all([])


# --- Step 4: storage helpers and ID generator -------------------------------

HEADER = "enrollment_id,student_name,email,course,fee_paid,status"


def test_read_all_returns_sample_rows(csv_file):
    rows = enrollment_service.read_all()
    assert [r["student_name"] for r in rows] == ["Arun", "Meena", "Ravi"]
    assert rows[0] == {
        "enrollment_id": "GMM8jvLWEfGfrmjGrMtqfQ",
        "student_name": "Arun",
        "email": "arun@example.com",
        "course": "Python",
        "fee_paid": 12000,
        "status": "Completed",
    }


def test_write_all_then_read_all_round_trips(csv_file):
    rows = enrollment_service.read_all()
    rows[1]["fee_paid"] = 20000
    rows[1]["status"] = "Completed"
    rows.append({
        "enrollment_id": "AAAAAAAAAAAAAAAAAAAAAA",
        "student_name": "Divya",
        "email": "divya@example.com",
        "course": "FastAPI",
        "fee_paid": 0,
        "status": "Active",
    })
    enrollment_service.write_all(rows)
    assert enrollment_service.read_all() == rows


def test_header_kept_after_deleting_last_row(csv_file):
    enrollment_service.write_all([])
    assert csv_file.read_text(encoding="utf-8").strip() == HEADER
    assert enrollment_service.read_all() == []


def test_generated_id_format():
    new_id = enrollment_service.generate_id([])
    assert len(new_id) == 22
    assert re.fullmatch(r"[A-Za-z0-9_-]{22}", new_id)
    decoded = uuid.UUID(bytes=base64.urlsafe_b64decode(new_id + "=="))
    assert decoded.version == 1


def test_generated_ids_are_unique():
    ids = [enrollment_service.generate_id([]) for _ in range(1000)]
    assert len(set(ids)) == len(ids)


def test_generate_id_regenerates_on_collision(monkeypatch):
    candidates = iter(["TAKEN_ID_0000000000000", "FRESH_ID_0000000000000"])
    monkeypatch.setattr(enrollment_service, "_new_uuid1_id", lambda: next(candidates))
    assert enrollment_service.generate_id(["TAKEN_ID_0000000000000"]) == "FRESH_ID_0000000000000"


# --- Fix 1: atomic CSV writes -----------------------------------------------


def test_failed_write_leaves_csv_intact(csv_file):
    original = csv_file.read_bytes()
    bad_rows = [{"enrollment_id": "X", "unexpected": "boom"}]  # DictWriter raises mid-write
    with pytest.raises(ValueError):
        enrollment_service.write_all(bad_rows)
    assert csv_file.read_bytes() == original
    assert list(csv_file.parent.glob("*.tmp")) == []


# --- Fix 2: storage failures raise StorageError -----------------------------


def test_read_missing_file_raises_storage_error(csv_file):
    csv_file.unlink()
    with pytest.raises(enrollment_service.StorageError):
        enrollment_service.read_all()


def test_read_bad_fee_raises_storage_error(csv_file):
    csv_file.write_text(HEADER + "\nX,A,a@example.com,Python,abc,Active\n", encoding="utf-8")
    with pytest.raises(enrollment_service.StorageError, match="line 2"):
        enrollment_service.read_all()


def test_read_wrong_header_raises_storage_error(csv_file):
    csv_file.write_text("id,name\n1,A\n", encoding="utf-8")
    with pytest.raises(enrollment_service.StorageError, match="header"):
        enrollment_service.read_all()


def test_write_os_failure_raises_storage_error(csv_file, monkeypatch):
    original = csv_file.read_bytes()

    def fail_replace(src, dst):
        raise PermissionError("file is locked")

    monkeypatch.setattr(enrollment_service.os, "replace", fail_replace)
    with pytest.raises(enrollment_service.StorageError):
        enrollment_service.write_all([])
    assert csv_file.read_bytes() == original
    assert list(csv_file.parent.glob("*.tmp")) == []


# --- Fix 6: concurrent requests must not overwrite each other ---------------


def _row(n):
    return {
        "enrollment_id": f"ID{n:020d}",
        "student_name": f"Student {n}",
        "email": f"s{n}@example.com",
        "course": "Python",
        "fee_paid": 0,
        "status": "Active",
    }


def test_concurrent_edits_do_not_lose_rows(csv_file, monkeypatch):
    import threading
    import time

    real_read_all = enrollment_service.read_all

    def slow_read_all():
        rows = real_read_all()
        time.sleep(0.01)  # widen the read-then-write window so a race would show up
        return rows

    monkeypatch.setattr(enrollment_service, "read_all", slow_read_all)

    def add(n):
        with enrollment_service.edit_rows() as rows:
            rows.append(_row(n))

    threads = [threading.Thread(target=add, args=(n,)) for n in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    rows = real_read_all()
    assert len(rows) == 3 + 20
    assert {f"Student {n}" for n in range(20)} <= {r["student_name"] for r in rows}


def test_edit_rows_saves_nothing_on_error(csv_file):
    original = csv_file.read_bytes()
    with pytest.raises(RuntimeError):
        with enrollment_service.edit_rows() as rows:
            rows.append(_row(1))
            raise RuntimeError("business rule failed")
    assert csv_file.read_bytes() == original


def test_reads_during_writes_do_not_break_saves(csv_file):
    import threading

    errors = []

    def writer(n):
        try:
            with enrollment_service.edit_rows() as rows:
                rows.append(_row(n))
        except Exception as e:  # collect so the test can report them
            errors.append(e)

    def reader():
        try:
            for _ in range(20):
                enrollment_service.read_all()
        except Exception as e:
            errors.append(e)

    threads = [threading.Thread(target=writer, args=(n,)) for n in range(20)]
    threads += [threading.Thread(target=reader) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert errors == []
    assert len(enrollment_service.read_all()) == 3 + 20


# --- Fix 5: sample data follows the business rules --------------------------

# Rules 3 and 5, taken from the service so the test and the code cannot drift.
RULE_COURSE_FEES = enrollment_service.COURSE_FEES
RULE_STATUSES = set(enrollment_service.STATUSES)
# Rules 1 and 2 length limits, taken from the schemas for the same reason.
from app.main import EMAIL_MAX_LENGTH, NAME_MAX_LENGTH  # noqa: E402


def test_service_constants_match_rules_doc():
    # Pins the constants to docs/api-business-rules.md rules 3 and 5.
    assert RULE_COURSE_FEES == {"Python": 12000, "Playwright": 15000, "FastAPI": 10000}
    assert RULE_STATUSES == {"Active", "Completed", "Cancelled"}


def test_schema_limits_match_rules_doc():
    # Pins the length limits to docs/api-business-rules.md rules 1 and 2.
    assert (NAME_MAX_LENGTH, EMAIL_MAX_LENGTH) == (100, 254)


def test_sample_csv_follows_business_rules():
    # Reads the real CSV directly (read-only) so bad data is caught. It checks
    # only that every row follows the rules, not which rows exist: the app
    # changes this file in normal use, and a file with no rows is valid.
    with open(REAL_CSV, newline="", encoding="utf-8") as f:
        rows = list(__import__("csv").DictReader(f))

    emails = [r["email"].lower() for r in rows]
    assert len(emails) == len(set(emails)), "rule 2: emails must be unique"

    for r in rows:
        who = r["student_name"] or r["enrollment_id"]
        fee = int(r["fee_paid"])
        assert r["student_name"].strip(), f"rule 1: {who} has an empty name"
        assert len(r["student_name"]) <= NAME_MAX_LENGTH, f"rule 1: {who} name is too long"
        assert re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", r["email"]), f"rule 2: {who} email"
        assert len(r["email"]) <= EMAIL_MAX_LENGTH, f"rule 2: {who} email is too long"
        assert r["course"] in RULE_COURSE_FEES, f"rule 3: {who} course"
        total = RULE_COURSE_FEES[r["course"]]
        assert 0 <= fee <= total, f"rule 4: {who} fee_paid out of range"
        assert r["status"] in RULE_STATUSES, f"rule 5: {who} status"
        if r["status"] == "Completed":
            assert fee == total, f"rule 7: {who} is Completed without the full fee"


# --- Step 5: read operations ------------------------------------------------


def _enrollment(eid, name, course, status):
    return {
        "enrollment_id": eid,
        "student_name": name,
        "email": f"{name.lower().replace(' ', '.')}@example.com",
        "course": course,
        "fee_paid": 0,
        "status": status,
    }


@pytest.fixture
def mixed_rows(csv_file):
    """Replace the copy's rows with a mix of courses and statuses for filtering."""
    rows = [
        _enrollment("ID01", "Arun Kumar", "Python", "Active"),
        _enrollment("ID02", "Meena", "Playwright", "Completed"),
        _enrollment("ID03", "Ravi", "FastAPI", "Active"),
        _enrollment("ID04", "Karuna", "FastAPI", "Cancelled"),
        _enrollment("ID05", "Varun", "Python", "Completed"),
    ]
    enrollment_service.write_all(rows)
    return rows


def _ids(rows):
    return [r["enrollment_id"] for r in rows]


def test_list_returns_all_without_filters(mixed_rows):
    assert enrollment_service.list_enrollments() == mixed_rows


def test_list_filters_by_course(mixed_rows):
    assert _ids(enrollment_service.list_enrollments(course="FastAPI")) == ["ID03", "ID04"]


def test_list_filters_by_status(mixed_rows):
    assert _ids(enrollment_service.list_enrollments(status="Completed")) == ["ID02", "ID05"]


def test_list_filters_by_search(mixed_rows):
    assert _ids(enrollment_service.list_enrollments(search="run")) == ["ID01", "ID04", "ID05"]


def test_search_is_case_insensitive_partial(mixed_rows):
    assert _ids(enrollment_service.list_enrollments(search="KUM")) == ["ID01"]
    assert _ids(enrollment_service.list_enrollments(search="meEN")) == ["ID02"]


def test_list_combines_filters_with_and(mixed_rows):
    assert _ids(enrollment_service.list_enrollments(course="FastAPI", status="Active")) == ["ID03"]
    assert _ids(enrollment_service.list_enrollments(course="Python", search="run")) == ["ID01", "ID05"]
    assert _ids(enrollment_service.list_enrollments(
        course="Python", status="Completed", search="var"
    )) == ["ID05"]


def test_list_returns_empty_when_nothing_matches(mixed_rows):
    assert enrollment_service.list_enrollments(course="Python", status="Cancelled") == []


def test_get_existing_id(mixed_rows):
    assert enrollment_service.get_enrollment("ID03") == mixed_rows[2]


def test_get_missing_id_raises_not_found(mixed_rows):
    with pytest.raises(enrollment_service.EnrollmentNotFound):
        enrollment_service.get_enrollment("NO_SUCH_ID")


# --- Step 6: write operations -----------------------------------------------
# Each test checks the CSV itself (via a fresh read_all) to prove the change
# was persisted, not just returned.

ARUN_ID = "GMM8jvLWEfGfrmjGrMtqfQ"
MEENA_ID = "GMOIIPLWEfGTAWjGrMtqfQ"


def test_create_persists_new_row(csv_file):
    created = enrollment_service.create_enrollment({
        "student_name": "Divya",
        "email": "divya@example.com",
        "course": "FastAPI",
        "fee_paid": 5000,
    })
    assert len(created["enrollment_id"]) == 22
    assert created["status"] == "Active"
    rows = enrollment_service.read_all()
    assert len(rows) == 4
    assert rows[-1] == created


def test_create_with_full_fee_still_starts_active(csv_file):
    # Rule 6: Completed is only ever set by an explicit user request.
    created = enrollment_service.create_enrollment({
        "student_name": "Divya",
        "email": "divya@example.com",
        "course": "FastAPI",
        "fee_paid": 10000,
    })
    assert created["status"] == "Active"
    assert enrollment_service.get_enrollment(created["enrollment_id"])["status"] == "Active"


def test_create_ignores_client_supplied_id_and_status(csv_file):
    created = enrollment_service.create_enrollment({
        "enrollment_id": "CLIENT_CHOSEN_ID",
        "student_name": "Divya",
        "email": "divya@example.com",
        "course": "FastAPI",
        "fee_paid": 5000,
        "status": "Cancelled",
    })
    assert created["enrollment_id"] != "CLIENT_CHOSEN_ID"
    assert created["status"] == "Active"


def test_replace_persists_all_fields_and_keeps_id(csv_file):
    new_data = {
        "enrollment_id": "IGNORED",
        "student_name": "Arun K",
        "email": "arun.k@example.com",
        "course": "FastAPI",
        "fee_paid": 4000,
        "status": "Active",
    }
    updated = enrollment_service.replace_enrollment(ARUN_ID, new_data)
    expected = {**new_data, "enrollment_id": ARUN_ID}
    assert updated == expected
    assert enrollment_service.get_enrollment(ARUN_ID) == expected
    assert len(enrollment_service.read_all()) == 3


def test_patch_persists_only_supplied_fields(csv_file):
    before = enrollment_service.get_enrollment(MEENA_ID)
    updated = enrollment_service.patch_enrollment(MEENA_ID, {"status": "Cancelled"})
    assert updated == {**before, "status": "Cancelled"}
    assert enrollment_service.get_enrollment(MEENA_ID) == updated


def test_patch_cannot_change_id(csv_file):
    enrollment_service.patch_enrollment(MEENA_ID, {"enrollment_id": "NEW_ID"})
    assert enrollment_service.get_enrollment(MEENA_ID)["enrollment_id"] == MEENA_ID


def test_delete_removes_row_permanently(csv_file):
    enrollment_service.delete_enrollment(ARUN_ID)
    rows = enrollment_service.read_all()
    assert ARUN_ID not in [r["enrollment_id"] for r in rows]
    assert len(rows) == 2
    with pytest.raises(enrollment_service.EnrollmentNotFound):
        enrollment_service.get_enrollment(ARUN_ID)


def test_delete_last_row_keeps_header(csv_file):
    for row in enrollment_service.read_all():
        enrollment_service.delete_enrollment(row["enrollment_id"])
    assert csv_file.read_text(encoding="utf-8").strip() == HEADER


@pytest.mark.parametrize("operation", [
    lambda: enrollment_service.replace_enrollment("NO_SUCH_ID", {
        "student_name": "X", "email": "x@example.com", "course": "Python",
        "fee_paid": 0, "status": "Active",
    }),
    lambda: enrollment_service.patch_enrollment("NO_SUCH_ID", {"status": "Cancelled"}),
    lambda: enrollment_service.delete_enrollment("NO_SUCH_ID"),
], ids=["replace", "patch", "delete"])
def test_write_to_missing_id_raises_not_found_and_saves_nothing(csv_file, operation):
    original = csv_file.read_bytes()
    with pytest.raises(enrollment_service.EnrollmentNotFound):
        operation()
    assert csv_file.read_bytes() == original


# --- Step 7: Pydantic schemas -----------------------------------------------

from pydantic import ValidationError  # noqa: E402

from app.main import EnrollmentCreate, EnrollmentPatch, EnrollmentReplace  # noqa: E402

VALID_CREATE = {
    "student_name": "Divya",
    "email": "divya@example.com",
    "course": "FastAPI",
    "fee_paid": 5000,
}
VALID_REPLACE = {**VALID_CREATE, "status": "Active"}


def test_create_schema_accepts_valid_payload():
    assert EnrollmentCreate.model_validate(VALID_CREATE).model_dump() == VALID_CREATE


def test_replace_schema_accepts_valid_payload():
    assert EnrollmentReplace.model_validate(VALID_REPLACE).model_dump() == VALID_REPLACE


def test_create_schema_rejects_status():
    # Rules 6 and 11: the API sets status on create, so a client-sent status is an error.
    with pytest.raises(ValidationError) as exc_info:
        EnrollmentCreate.model_validate({**VALID_CREATE, "status": "Completed"})
    assert [(e["type"], e["loc"]) for e in exc_info.value.errors()] == [("extra_forbidden", ("status",))]


@pytest.mark.parametrize("field", ["student_name", "email", "course", "fee_paid"])
def test_create_schema_requires_field(field):
    payload = {k: v for k, v in VALID_CREATE.items() if k != field}
    with pytest.raises(ValidationError):
        EnrollmentCreate.model_validate(payload)


@pytest.mark.parametrize("field", ["student_name", "email", "course", "fee_paid", "status"])
def test_replace_schema_requires_field(field):
    payload = {k: v for k, v in VALID_REPLACE.items() if k != field}
    with pytest.raises(ValidationError):
        EnrollmentReplace.model_validate(payload)


def _email_of_length(n):
    domain = "@example.com"
    return "a" * (n - len(domain)) + domain


INVALID_FIELD_VALUES = [
    ("student_name", ""),
    ("student_name", "   "),
    pytest.param("student_name", "A" * (NAME_MAX_LENGTH + 1), id="student_name-too-long"),
    ("email", "not-an-email"),
    ("email", "divya@example"),
    ("email", "di vya@example.com"),
    ("email", "a@b@example.com"),
    pytest.param("email", _email_of_length(EMAIL_MAX_LENGTH + 1), id="email-too-long"),
    ("fee_paid", -1),
    ("fee_paid", 5000.5),
    ("fee_paid", "5000"),
    ("fee_paid", True),
]


@pytest.mark.parametrize("schema, base", [
    (EnrollmentCreate, VALID_CREATE),
    (EnrollmentReplace, VALID_REPLACE),
    (EnrollmentPatch, {}),
], ids=["create", "replace", "patch"])
@pytest.mark.parametrize("field, value", INVALID_FIELD_VALUES)
def test_schemas_reject_invalid_field_values(schema, base, field, value):
    with pytest.raises(ValidationError):
        schema.model_validate({**base, field: value})


def test_fee_paid_zero_is_allowed():
    assert EnrollmentCreate.model_validate({**VALID_CREATE, "fee_paid": 0}).fee_paid == 0


def test_name_and_email_at_max_length_are_allowed():
    payload = {
        **VALID_CREATE,
        "student_name": "A" * NAME_MAX_LENGTH,
        "email": _email_of_length(EMAIL_MAX_LENGTH),
    }
    model = EnrollmentCreate.model_validate(payload)
    assert (len(model.student_name), len(model.email)) == (NAME_MAX_LENGTH, EMAIL_MAX_LENGTH)


def test_patch_schema_accepts_empty_and_partial_payloads():
    assert EnrollmentPatch.model_validate({}).model_dump(exclude_unset=True) == {}
    patch = EnrollmentPatch.model_validate({"status": "Cancelled"})
    assert patch.model_dump(exclude_unset=True) == {"status": "Cancelled"}


def test_patch_schema_rejects_explicit_null():
    with pytest.raises(ValidationError):
        EnrollmentPatch.model_validate({"fee_paid": None})


# Rule 11: a field the schema does not define is rejected, not silently ignored.
UNKNOWN_FIELDS = [
    ("Status", "Cancelled"),     # misspelled field name
    ("enrollment_id", ARUN_ID),  # set by the API, never by the client
]


@pytest.mark.parametrize("schema, base", [
    (EnrollmentCreate, VALID_CREATE),
    (EnrollmentReplace, VALID_REPLACE),
    (EnrollmentPatch, {}),
], ids=["create", "replace", "patch"])
@pytest.mark.parametrize("field, value", UNKNOWN_FIELDS, ids=["misspelled", "enrollment_id"])
def test_schemas_reject_unknown_fields(schema, base, field, value):
    with pytest.raises(ValidationError) as exc_info:
        schema.model_validate({**base, field: value})
    assert [(e["type"], e["loc"]) for e in exc_info.value.errors()] == [("extra_forbidden", (field,))]


# --- Step 8: routes ---------------------------------------------------------

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture
def client(csv_file):
    return TestClient(app)


def test_route_list_all(client):
    response = client.get("/enrollments")
    assert response.status_code == 200
    body = response.json()
    assert [r["student_name"] for r in body["items"]] == ["Arun", "Meena", "Ravi"]
    assert body["count"] == 3
    assert body["message"] == "3 enrollments found"


def test_route_list_with_filters(client, mixed_rows):
    response = client.get("/enrollments", params={"course": "FastAPI", "status": "Active"})
    assert response.status_code == 200
    assert _ids(response.json()["items"]) == ["ID03"]
    assert response.json()["message"] == "1 enrollment found"
    response = client.get("/enrollments", params={"search": "RUN", "course": "Python"})
    assert _ids(response.json()["items"]) == ["ID01", "ID05"]


# Rule 12: an empty list is 200 with a readable message, never 404 (UAT comment 1)

def test_route_list_no_match_returns_200_with_message(client):
    response = client.get("/enrollments", params={"course": "Java"})
    assert response.status_code == 200
    assert response.json() == {"count": 0, "items": [], "message": "No enrollments match the filters"}


def test_route_list_empty_store_returns_200_with_message(client):
    enrollment_service.write_all([])
    response = client.get("/enrollments")
    assert response.status_code == 200
    assert response.json() == {"count": 0, "items": [], "message": "No enrollments found"}


def test_route_get_existing(client):
    response = client.get(f"/enrollments/{ARUN_ID}")
    assert response.status_code == 200
    assert response.json() == {
        "enrollment_id": ARUN_ID,
        "student_name": "Arun",
        "email": "arun@example.com",
        "course": "Python",
        "fee_paid": 12000,
        "status": "Completed",
    }


def test_route_get_missing_returns_404(client):
    response = client.get("/enrollments/NO_SUCH_ID")
    assert response.status_code == 404
    assert "detail" in response.json()


def test_route_create_returns_201_and_persists(client):
    response = client.post("/enrollments", json=VALID_CREATE)
    assert response.status_code == 201
    body = response.json()
    assert body == {**VALID_CREATE, "enrollment_id": body["enrollment_id"], "status": "Active"}
    assert enrollment_service.get_enrollment(body["enrollment_id"]) == body


def test_route_create_invalid_body_returns_422(client, csv_file):
    original = csv_file.read_bytes()
    response = client.post("/enrollments", json={**VALID_CREATE, "email": "nope"})
    assert response.status_code == 422
    assert "detail" in response.json()
    assert csv_file.read_bytes() == original


def test_route_replace_returns_200_and_persists(client):
    payload = {**VALID_REPLACE, "student_name": "Arun K", "email": "arun.k@example.com"}
    response = client.put(f"/enrollments/{ARUN_ID}", json=payload)
    assert response.status_code == 200
    assert response.json() == {**payload, "enrollment_id": ARUN_ID}
    assert enrollment_service.get_enrollment(ARUN_ID) == response.json()


def test_route_patch_returns_200_and_changes_only_sent_fields(client):
    before = enrollment_service.get_enrollment(MEENA_ID)
    response = client.patch(f"/enrollments/{MEENA_ID}", json={"status": "Cancelled"})
    assert response.status_code == 200
    assert response.json() == {**before, "status": "Cancelled"}
    assert enrollment_service.get_enrollment(MEENA_ID) == response.json()


def test_route_delete_returns_204_and_removes_row(client):
    response = client.delete(f"/enrollments/{ARUN_ID}")
    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"/enrollments/{ARUN_ID}").status_code == 404


@pytest.mark.parametrize("method, body", [
    ("put", VALID_REPLACE),
    ("patch", {"status": "Cancelled"}),
    ("delete", None),
])
def test_route_write_to_missing_id_returns_404(client, method, body):
    response = client.request(method.upper(), "/enrollments/NO_SUCH_ID", json=body)
    assert response.status_code == 404


def test_route_storage_failure_returns_500_without_internals(client, csv_file):
    csv_file.unlink()
    response = client.get("/enrollments")
    assert response.status_code == 500
    assert response.json() == {"detail": "Enrollment storage is unavailable", "errors": []}


def _csv_missing(csv_file, monkeypatch):
    csv_file.unlink()


def _csv_locked(csv_file, monkeypatch):
    def fail_replace(src, dst):
        raise PermissionError("file is locked")

    monkeypatch.setattr(enrollment_service.os, "replace", fail_replace)


# Fix 10: the client gets only a generic 500, so the cause must reach the
# server log, together with the request that hit it.
@pytest.mark.parametrize("break_storage, method, url, cause", [
    (_csv_missing, "GET", "/enrollments", FileNotFoundError),
    (_csv_locked, "DELETE", f"/enrollments/{ARUN_ID}", PermissionError),
], ids=["read-fails", "save-fails"])
def test_route_storage_failure_is_logged_with_cause(
    client, csv_file, monkeypatch, caplog, break_storage, method, url, cause
):
    break_storage(csv_file, monkeypatch)
    response = client.request(method, url)
    assert response.status_code == 500
    [record] = [r for r in caplog.records if r.name == "app.main"]
    assert record.levelno == logging.ERROR
    assert record.getMessage() == f"Enrollment storage failed on {method} {url}"
    assert isinstance(record.exc_info[1], enrollment_service.StorageError)
    assert isinstance(record.exc_info[1].__cause__, cause)


def test_favicon_route_serves_project_icon(client):
    response = client.get("/favicon.ico")
    favicon_path = Path(__file__).resolve().parent.parent / "favicon.ico"

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/x-icon"
    assert response.content == favicon_path.read_bytes()


def test_swagger_docs_use_project_favicon(client):
    response = client.get("/docs")

    assert response.status_code == 200
    assert "/favicon.ico?v=3" in response.text
    assert client.get("/docs/oauth2-redirect").status_code == 200


# --- Step 9: service rules --------------------------------------------------
# Service-level checks: the right exception, and nothing saved on rejection.
# Test data (tests/data/enrollments.csv): Arun (Python, 12000, Completed),
# Meena (Playwright, 15000, Completed), Ravi (FastAPI, 10000, Completed).

RAVI_ID = "GMOIevLWEfGS7WjGrMtqfQ"
RuleViolation = enrollment_service.RuleViolation
DuplicateEmail = enrollment_service.DuplicateEmail


def _new(**overrides):
    return {**VALID_CREATE, **overrides}


def _replacement(**overrides):
    return {**VALID_REPLACE, **overrides}


@pytest.fixture
def unchanged(csv_file):
    """Assert the CSV is byte-for-byte unchanged when the test finishes."""
    original = csv_file.read_bytes()
    yield
    assert csv_file.read_bytes() == original


# Rule 2: unique email, case-insensitive -> DuplicateEmail (409)

def test_create_duplicate_email_rejected(unchanged):
    with pytest.raises(DuplicateEmail):
        enrollment_service.create_enrollment(_new(email="ARUN@Example.com"))


def test_replace_with_another_enrollments_email_rejected(unchanged):
    with pytest.raises(DuplicateEmail):
        enrollment_service.replace_enrollment(ARUN_ID, _replacement(email="meena@example.com"))


def test_patch_with_another_enrollments_email_rejected(unchanged):
    with pytest.raises(DuplicateEmail):
        enrollment_service.patch_enrollment(ARUN_ID, {"email": "Ravi@example.com"})


def test_keeping_own_email_is_allowed(csv_file):
    updated = enrollment_service.patch_enrollment(ARUN_ID, {"email": "ARUN@example.com", "student_name": "Arun K"})
    assert updated["student_name"] == "Arun K"


# Rule 3: course must be one of the three -> RuleViolation (422)

@pytest.mark.parametrize("course", ["Java", "python", ""])
def test_unknown_course_rejected(unchanged, course):
    with pytest.raises(RuleViolation):
        enrollment_service.create_enrollment(_new(course=course))


# Rule 4: fee_paid cannot exceed the course fee -> RuleViolation (422)

def test_create_fee_above_course_fee_rejected(unchanged):
    with pytest.raises(RuleViolation):
        enrollment_service.create_enrollment(_new(course="FastAPI", fee_paid=10001))


def test_fee_equal_to_course_fee_allowed(csv_file):
    assert enrollment_service.create_enrollment(_new(course="FastAPI", fee_paid=10000))["fee_paid"] == 10000


def test_patch_course_change_revalidates_stored_fee(unchanged):
    # Meena has paid 15000 (Playwright); FastAPI's fee is only 10000.
    with pytest.raises(RuleViolation):
        enrollment_service.patch_enrollment(MEENA_ID, {"course": "FastAPI", "status": "Active"})


def test_patch_course_change_revalidates_supplied_fee(unchanged):
    with pytest.raises(RuleViolation):
        enrollment_service.patch_enrollment(ARUN_ID, {"course": "FastAPI", "fee_paid": 11000, "status": "Active"})


def test_patch_course_change_with_fitting_fee_allowed(csv_file):
    updated = enrollment_service.patch_enrollment(
        ARUN_ID, {"course": "FastAPI", "fee_paid": 9000, "status": "Active"}
    )
    assert (updated["course"], updated["fee_paid"]) == ("FastAPI", 9000)


# Rule 5: status must be one of the three -> RuleViolation (422)

@pytest.mark.parametrize("status", ["Pending", "active", ""])
def test_unknown_status_rejected(unchanged, status):
    with pytest.raises(RuleViolation):
        enrollment_service.patch_enrollment(ARUN_ID, {"status": status})


# Rule 6: new enrollments always start Active (covered by
# test_create_with_full_fee_still_starts_active in Step 6).

# Rule 7: Completed only with the full fee; status never changes by itself

def test_set_completed_with_partial_fee_rejected(unchanged):
    with pytest.raises(RuleViolation):
        enrollment_service.replace_enrollment(ARUN_ID, _replacement(course="Python", fee_paid=11999, status="Completed"))


def test_lowering_fee_on_completed_rejected(unchanged):
    with pytest.raises(RuleViolation):
        enrollment_service.patch_enrollment(RAVI_ID, {"fee_paid": 9000})


def test_changing_course_on_completed_rejected(unchanged):
    # Ravi paid 10000 = full FastAPI fee, but only part of the Python fee.
    with pytest.raises(RuleViolation):
        enrollment_service.patch_enrollment(RAVI_ID, {"course": "Python"})


def test_lowering_fee_and_setting_active_together_allowed(csv_file):
    updated = enrollment_service.patch_enrollment(RAVI_ID, {"fee_paid": 9000, "status": "Active"})
    assert (updated["fee_paid"], updated["status"]) == (9000, "Active")


def test_reaching_full_fee_does_not_auto_complete(csv_file):
    created = enrollment_service.create_enrollment(_new(course="FastAPI", fee_paid=5000))
    updated = enrollment_service.patch_enrollment(created["enrollment_id"], {"fee_paid": 10000})
    assert updated["status"] == "Active"


def test_user_marks_completed_with_full_fee(csv_file):
    created = enrollment_service.create_enrollment(_new(course="FastAPI", fee_paid=10000))
    updated = enrollment_service.patch_enrollment(created["enrollment_id"], {"status": "Completed"})
    assert updated["status"] == "Completed"
    assert enrollment_service.get_enrollment(created["enrollment_id"])["status"] == "Completed"


def test_completed_can_be_set_back_to_active(csv_file):
    assert enrollment_service.patch_enrollment(RAVI_ID, {"status": "Active"})["status"] == "Active"


# Rule 7: Cancelled is not affected by fee changes

def test_fee_change_on_cancelled_keeps_cancelled(csv_file):
    enrollment_service.patch_enrollment(RAVI_ID, {"status": "Cancelled"})
    updated = enrollment_service.patch_enrollment(RAVI_ID, {"fee_paid": 0})
    assert (updated["fee_paid"], updated["status"]) == (0, "Cancelled")


# Rule 8: Cancelled is terminal

@pytest.mark.parametrize("current", ["Active", "Completed"])
def test_active_or_completed_can_be_cancelled(csv_file, current):
    enrollment_service.patch_enrollment(RAVI_ID, {"status": current})
    assert enrollment_service.patch_enrollment(RAVI_ID, {"status": "Cancelled"})["status"] == "Cancelled"


@pytest.mark.parametrize("new_status", ["Active", "Completed"])
def test_cancelled_cannot_change_back(csv_file, new_status):
    enrollment_service.patch_enrollment(RAVI_ID, {"status": "Cancelled"})
    original = csv_file.read_bytes()
    with pytest.raises(RuleViolation):
        enrollment_service.patch_enrollment(RAVI_ID, {"status": new_status})
    with pytest.raises(RuleViolation):
        enrollment_service.replace_enrollment(RAVI_ID, _replacement(course="FastAPI", fee_paid=10000, status=new_status))
    assert csv_file.read_bytes() == original


# --- Step 10: rule tests through the API ------------------------------------
# One test per rule, checking the HTTP status code, the `detail` field, and
# that nothing was saved.


def _assert_error(response, code, field=None):
    """Rule 13: detail is a sentence; errors names the field, when there is one."""
    assert response.status_code == code, response.text
    body = response.json()
    assert set(body) == {"detail", "errors"}
    assert isinstance(body["detail"], str)
    if field is not None:
        assert [e["field"] for e in body["errors"]] == [field]
        subject = "Request body" if field == "body" else field
        assert body["detail"] == f"{subject} {body['errors'][0]['message']}"


# Rule 1: student_name cannot be empty -> 422 (schema)
def test_api_rule1_empty_name_422(client, unchanged):
    response = client.post("/enrollments", json={**VALID_CREATE, "student_name": " "})
    _assert_error(response, 422, "student_name")
    assert response.json()["detail"] == "student_name must not be empty"


# Rule 2a: email format -> 422 (schema)
def test_api_rule2_bad_email_format_422(client, unchanged):
    response = client.patch(f"/enrollments/{ARUN_ID}", json={"email": "arun.example.com"})
    _assert_error(response, 422, "email")
    assert response.json()["detail"] == "email must be a valid email address"


# Rules 1 and 2: length limits -> 422 (schema). Without them, an oversized value
# was saved (201) and then broke every read of the CSV (every request 500).
@pytest.mark.parametrize("field, value", [
    ("student_name", "A" * 200_000),
    ("email", "a" * 200_000 + "@example.com"),
], ids=["name", "email"])
def test_api_rules1_2_oversized_text_422(client, unchanged, field, value):
    assert client.post("/enrollments", json={**VALID_CREATE, field: value}).status_code == 422
    assert client.get("/enrollments").status_code == 200


# Rule 2b: email unique, case-insensitive -> 409 on POST, PUT, PATCH
def test_api_rule2_duplicate_email_post_409(client, unchanged):
    _assert_error(client.post("/enrollments", json={**VALID_CREATE, "email": "ARUN@example.com"}), 409)


def test_api_rule2_duplicate_email_put_409(client, unchanged):
    payload = {**VALID_REPLACE, "email": "Meena@Example.com"}
    _assert_error(client.put(f"/enrollments/{ARUN_ID}", json=payload), 409)


def test_api_rule2_duplicate_email_patch_409(client, unchanged):
    _assert_error(client.patch(f"/enrollments/{ARUN_ID}", json={"email": "ravi@example.com"}), 409)


# Rule 3: course must be Python, Playwright or FastAPI -> 422
def test_api_rule3_unknown_course_422(client, unchanged):
    _assert_error(client.post("/enrollments", json={**VALID_CREATE, "course": "Java"}), 422)


# Rule 4a: fee_paid non-negative integer -> 422 (schema)
def test_api_rule4_negative_fee_422(client, unchanged):
    response = client.post("/enrollments", json={**VALID_CREATE, "fee_paid": -100})
    assert response.status_code == 422


# Rule 4b: fee_paid cannot exceed the course fee -> 422
def test_api_rule4_fee_above_course_fee_422(client, unchanged):
    _assert_error(client.post("/enrollments", json={**VALID_CREATE, "fee_paid": 10001}), 422)


# Rule 4c: PATCH changing course revalidates the stored fee -> 422
def test_api_rule4_patch_course_revalidates_stored_fee_422(client, unchanged):
    payload = {"course": "FastAPI", "status": "Active"}  # Meena's stored 15000 > 10000
    _assert_error(client.patch(f"/enrollments/{MEENA_ID}", json=payload), 422)


# Rule 5: status must be Active, Completed or Cancelled -> 422
def test_api_rule5_unknown_status_422(client, unchanged):
    _assert_error(client.patch(f"/enrollments/{ARUN_ID}", json={"status": "Pending"}), 422)


# Rule 6: new enrollment always starts Active, even with the full fee -> 201
def test_api_rule6_full_fee_create_is_active(client):
    response = client.post("/enrollments", json={**VALID_CREATE, "fee_paid": 10000})
    assert response.status_code == 201
    assert response.json()["status"] == "Active"


# Rule 7a: Completed with a partial fee -> 422
def test_api_rule7_completed_with_partial_fee_422(client, unchanged):
    payload = {**VALID_REPLACE, "status": "Completed"}  # FastAPI, fee 5000
    _assert_error(client.put(f"/enrollments/{ARUN_ID}", json=payload), 422)


# Rule 7b: lowering the fee on a Completed enrollment -> 422
def test_api_rule7_lower_fee_on_completed_422(client, unchanged):
    _assert_error(client.patch(f"/enrollments/{RAVI_ID}", json={"fee_paid": 9000}), 422)


# Rule 7c: status never changes by itself; the user marks Completed -> 200
def test_api_rule7_user_marks_completed(client):
    created = client.post("/enrollments", json={**VALID_CREATE, "fee_paid": 5000}).json()
    paid = client.patch(f"/enrollments/{created['enrollment_id']}", json={"fee_paid": 10000})
    assert paid.status_code == 200
    assert paid.json()["status"] == "Active"
    marked = client.patch(f"/enrollments/{created['enrollment_id']}", json={"status": "Completed"})
    assert marked.status_code == 200
    assert marked.json()["status"] == "Completed"


# Rule 7d: Cancelled is not affected by fee changes -> 200
def test_api_rule7_fee_change_on_cancelled_stays_cancelled(client):
    assert client.patch(f"/enrollments/{RAVI_ID}", json={"status": "Cancelled"}).status_code == 200
    response = client.patch(f"/enrollments/{RAVI_ID}", json={"fee_paid": 0})
    assert response.status_code == 200
    assert response.json()["status"] == "Cancelled"


# Rule 8: Cancelled cannot change back -> 422
def test_api_rule8_cancelled_is_terminal_422(client, csv_file):
    assert client.patch(f"/enrollments/{RAVI_ID}", json={"status": "Cancelled"}).status_code == 200
    original = csv_file.read_bytes()
    _assert_error(client.patch(f"/enrollments/{RAVI_ID}", json={"status": "Active"}), 422)
    assert csv_file.read_bytes() == original


# Rule 11: a field the body does not define -> 422 naming the field; nothing saved.
#   Before, it was silently ignored: the misspelled PATCH returned 200 and
#   changed nothing, and the POST and PUT succeeded without it.
@pytest.mark.parametrize("method, url, body, field", [
    ("POST", "/enrollments", {**VALID_CREATE, "status": "Completed"}, "status"),
    ("PUT", f"/enrollments/{ARUN_ID}", {**VALID_REPLACE, "enrollment_id": ARUN_ID}, "enrollment_id"),
    ("PATCH", f"/enrollments/{ARUN_ID}", {"Status": "Cancelled"}, "Status"),
], ids=["post-status", "put-enrollment_id", "patch-misspelled"])
def test_api_rule11_unknown_field_422(client, unchanged, method, url, body, field):
    response = client.request(method, url, json=body)
    assert response.status_code == 422
    assert response.json() == {
        "detail": f"{field} is not an accepted field",
        "errors": [{"field": field, "message": "is not an accepted field"}],
    }


# --- Rule 13: readable error responses (UAT comment 2) ----------------------
# Every error is {"detail": "<sentence>", "errors": [{"field", "message"}]}.

from app.main import NAME_MAX_LENGTH  # noqa: E402


@pytest.mark.parametrize("body, field, message", [
    ({k: v for k, v in VALID_CREATE.items() if k != "email"}, "email", "is required"),
    ({**VALID_CREATE, "fee_paid": "5000"}, "fee_paid", "must be a whole number"),
    ({**VALID_CREATE, "fee_paid": 50.5}, "fee_paid", "must be a whole number"),
    ({**VALID_CREATE, "fee_paid": -1}, "fee_paid", "must be 0 or more"),
    ({**VALID_CREATE, "student_name": 42}, "student_name", "must be text"),
    ({**VALID_CREATE, "student_name": "x" * (NAME_MAX_LENGTH + 1)}, "student_name",
     f"must be at most {NAME_MAX_LENGTH} characters"),
    ({**VALID_CREATE, "id": "x"}, "id", "is not an accepted field"),
], ids=["missing", "fee-string", "fee-float", "fee-negative", "name-not-text", "name-too-long", "extra"])
def test_field_check_messages_are_readable(client, unchanged, body, field, message):
    response = client.post("/enrollments", json=body)
    _assert_error(response, 422, field)
    assert response.json()["errors"] == [{"field": field, "message": message}]


def test_several_problems_listed_in_one_sentence(client, unchanged):
    response = client.put(f"/enrollments/{ARUN_ID}", json={"student_name": "A"})
    assert response.status_code == 422
    body = response.json()
    assert [e["field"] for e in body["errors"]] == ["email", "course", "fee_paid", "status"]
    assert body["detail"] == (
        "4 problems with the request: email is required; course is required; "
        "fee_paid is required; status is required"
    )


def test_patch_null_names_the_field(client, unchanged):
    response = client.patch(f"/enrollments/{ARUN_ID}", json={"fee_paid": None})
    _assert_error(response, 422, "fee_paid")
    assert response.json()["detail"] == "fee_paid cannot be null"


def test_invalid_json_body(client, unchanged):
    response = client.patch(
        f"/enrollments/{ARUN_ID}", content="{bad", headers={"content-type": "application/json"}
    )
    _assert_error(response, 422, "body")
    assert response.json()["detail"] == "Request body is not valid JSON"


def test_missing_body(client, unchanged):
    response = client.post("/enrollments")
    _assert_error(response, 422, "body")
    assert response.json()["detail"] == "Request body is required"


def test_errors_never_echo_submitted_values(client, unchanged):
    secret = "Q" * 5000
    response = client.post("/enrollments", json={**VALID_CREATE, "student_name": secret, "email": secret})
    assert response.status_code == 422
    assert "QQQQ" not in response.text


@pytest.mark.parametrize("method, url, body, code, field", [
    ("PATCH", f"/enrollments/{ARUN_ID}", {"course": "Java"}, 422, "course"),
    ("PATCH", f"/enrollments/{RAVI_ID}", {"fee_paid": 10001}, 422, "fee_paid"),
    ("PATCH", f"/enrollments/{ARUN_ID}", {"status": "Pending"}, 422, "status"),
    ("PATCH", f"/enrollments/{RAVI_ID}", {"fee_paid": 9000}, 422, "status"),
    ("POST", "/enrollments", {**VALID_CREATE, "email": "MEENA@example.com"}, 409, "email"),
], ids=["course", "fee", "status", "completed-partial-fee", "duplicate-email"])
def test_business_rule_errors_name_the_field(client, unchanged, method, url, body, code, field):
    response = client.request(method, url, json=body)
    _assert_error(response, code, field)
    assert "MEENA" not in response.text


def test_not_found_and_unknown_routes_use_same_shape(client):
    response = client.get("/enrollments/NO_SUCH_ID")
    assert response.status_code == 404
    assert response.json() == {"detail": "Enrollment NO_SUCH_ID not found", "errors": []}
    response = client.get("/no-such-route")
    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found", "errors": []}
    response = client.post(f"/enrollments/{ARUN_ID}", json={})
    assert response.status_code == 405
    assert set(response.json()) == {"detail", "errors"}
    assert "allow" in response.headers


def test_openapi_documents_error_shape(client):
    spec = client.get("/openapi.json").json()
    assert "ErrorResponse" in spec["components"]["schemas"]
    assert "HTTPValidationError" not in spec["components"]["schemas"]
    for path, operations in spec["paths"].items():
        for method, operation in operations.items():
            for code, response in operation["responses"].items():
                if code.startswith(("4", "5")):
                    ref = response["content"]["application/json"]["schema"]["$ref"]
                    assert ref.endswith("/ErrorResponse"), (method, path, code)
