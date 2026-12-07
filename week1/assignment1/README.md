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
│   └── api-business-rules.md
├── tests/
│   └── test_enrollments.py
└── requirements.txt
```

- `app/main.py` — FastAPI application, HTTP routes, and Pydantic request and
  response schemas.
- `app/enrollment_service.py` — Enrollment business rules and CSV reading and
  writing.
- `data/enrollments.csv` — Persistent enrollment records.
- `tests/test_enrollments.py` — Automated tests for API behavior and rules.
- `docs/api-business-rules.md` — Source of truth for API behavior, validations,
  storage requirements, and unresolved decisions.
- `requirements.txt` — Python package dependencies.

## API and implementation details

See [the API and business rules](docs/api-business-rules.md) for the planned
operations and behavior. Keep that document authoritative for feature
requirements; this README is the project map.
