# Student Enrollment API

## Purpose

A FastAPI application for reading and managing student enrollments stored in
CSV files. JSON is used for API requests and responses; CSV is the persistent
data store.

## Project layout

```text
assignment1/
├── app/
│   ├── main.py
│   └── enrollment_service.py
├── data/
│   └── enrollments.csv
├── docs/
│   ├── api-business-rules.md
│   ├── change-log.md
│   ├── fix-journal.md
│   └── plan-of-action.md
├── tests/
│   ├── data/
│   │   └── enrollments.csv
│   └── test_enrollments.py
├── favicon.ico
├── CLAUDE.md
└── pytest.ini
```

- `app/main.py` — FastAPI application, HTTP routes, and Pydantic request and
  response schemas.
- `app/enrollment_service.py` — Enrollment business rules and CSV reading and
  writing.
- `data/enrollments.csv` — Persistent enrollment records.
- `tests/test_enrollments.py` — Automated tests for API behavior and rules.
- `tests/data/enrollments.csv` — Fixed test data. Each test runs against a
  temporary copy, so the tests neither depend on nor change the real data.
- `favicon.ico` — Browser and Swagger UI icon, served at `/favicon.ico`.
- `docs/api-business-rules.md` — Source of truth for API behavior, validations,
  and storage requirements.
- `docs/change-log.md` — Record of changes to the business rules after
  implementation started: what changed, why, and what it affected.
- `docs/fix-journal.md` — Problems found in code reviews: what each fix
  changed and how it was verified.
- `docs/plan-of-action.md` — Build plan and progress tracker.
- `CLAUDE.md` — Working instructions for Claude Code on this project.
- `pytest.ini` — Test configuration, so `pytest -v` runs from this folder.

Dependencies come from `requirements.txt` at the repository root
(`../../requirements.txt`).

## API and implementation details

See [the API and business rules](docs/api-business-rules.md) for the planned
operations and behavior. Keep that document authoritative for feature
requirements; this README is the project map.
