"""Tests for enrollment API behavior, validation, and business rules belong here."""

import base64
import re
import shutil
import uuid
from pathlib import Path

import pytest

from app import enrollment_service

REAL_CSV = Path(__file__).resolve().parent.parent / "data" / "enrollments.csv"


@pytest.fixture
def csv_file(tmp_path, monkeypatch):
    """Give each test a fresh copy of the sample CSV and point the service at it."""
    copy = tmp_path / "enrollments.csv"
    shutil.copyfile(REAL_CSV, copy)
    monkeypatch.setattr(enrollment_service, "CSV_PATH", copy)
    return copy


# --- Step 3: test fixture ---------------------------------------------------


def test_fixture_copies_sample_csv(csv_file):
    assert csv_file != REAL_CSV
    assert csv_file.read_bytes() == REAL_CSV.read_bytes()


def test_fixture_points_service_at_copy(csv_file):
    assert enrollment_service.CSV_PATH == csv_file


def test_writing_copy_leaves_real_csv_untouched(csv_file):
    original = REAL_CSV.read_bytes()
    csv_file.write_text("enrollment_id,student_name,email,course,fee_paid,status\n")
    assert REAL_CSV.read_bytes() == original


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

# Copied from docs/api-business-rules.md (rules 3 and 5). Replace with the
# service's own constants once the business-rules step defines them.
RULE_COURSE_FEES = {"Python": 12000, "Playwright": 15000, "FastAPI": 10000}
RULE_STATUSES = {"Active", "Completed", "Cancelled"}


def test_sample_csv_follows_business_rules():
    # Reads the real CSV directly (read-only) so bad sample data is caught.
    with open(REAL_CSV, newline="", encoding="utf-8") as f:
        rows = list(__import__("csv").DictReader(f))
    assert rows, "sample CSV should not be empty"

    emails = [r["email"].lower() for r in rows]
    assert len(emails) == len(set(emails)), "rule 2: emails must be unique"

    for r in rows:
        who = r["student_name"] or r["enrollment_id"]
        fee = int(r["fee_paid"])
        assert r["student_name"].strip(), f"rule 1: {who} has an empty name"
        assert re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", r["email"]), f"rule 2: {who} email"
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


def test_create_schema_has_no_status_field():
    model = EnrollmentCreate.model_validate({**VALID_CREATE, "status": "Completed"})
    assert "status" not in model.model_dump()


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


INVALID_FIELD_VALUES = [
    ("student_name", ""),
    ("student_name", "   "),
    ("email", "not-an-email"),
    ("email", "divya@example"),
    ("email", "di vya@example.com"),
    ("email", "a@b@example.com"),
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


def test_patch_schema_accepts_empty_and_partial_payloads():
    assert EnrollmentPatch.model_validate({}).model_dump(exclude_unset=True) == {}
    patch = EnrollmentPatch.model_validate({"status": "Cancelled"})
    assert patch.model_dump(exclude_unset=True) == {"status": "Cancelled"}


def test_patch_schema_rejects_explicit_null():
    with pytest.raises(ValidationError):
        EnrollmentPatch.model_validate({"fee_paid": None})


# --- Step 8: routes ---------------------------------------------------------

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture
def client(csv_file):
    return TestClient(app)


def test_route_list_all(client):
    response = client.get("/enrollments")
    assert response.status_code == 200
    assert [r["student_name"] for r in response.json()] == ["Arun", "Meena", "Ravi"]


def test_route_list_with_filters(client, mixed_rows):
    response = client.get("/enrollments", params={"course": "FastAPI", "status": "Active"})
    assert response.status_code == 200
    assert _ids(response.json()) == ["ID03"]
    response = client.get("/enrollments", params={"search": "RUN", "course": "Python"})
    assert _ids(response.json()) == ["ID01", "ID05"]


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
    assert response.json() == {"detail": "Enrollment storage is unavailable"}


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
