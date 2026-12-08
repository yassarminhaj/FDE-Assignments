"""Tests for enrollment API behavior, validation, and business rules belong here."""

import shutil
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
