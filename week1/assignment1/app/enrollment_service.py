"""Enrollment business rules and CSV reading/writing logic belong here."""

from pathlib import Path

# Location of the persistent CSV store. Tests replace this with a temporary copy.
CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "enrollments.csv"
