# CLAUDE.md: Student Enrollment API

## Project

A FastAPI application for managing student enrollments. JSON for HTTP,
a single CSV file (`data/enrollments.csv`) for persistence, and Python's
built-in `csv` module only. No database, pandas, or in-memory-only storage.

## Source of truth

- `docs/api-business-rules.md` defines all API behavior and business rules.
  If the code and the doc disagree, follow the doc and flag the mismatch.
- The owner has already decided the open questions. Do not re-ask them.
  The current decisions are recorded in the doc.
- `docs/plan-of-action.md` is the build plan and tracks progress.
- `docs/change-log.md` records every change to the meaning of
  `api-business-rules.md`. When a rule changes, update the rules doc, then add
  a log entry (newest first) with type, rules changed, before/after, who
  decided, why, and impact on code, tests, and the plan. Skip typo fixes and
  rewording that keeps the meaning.

## Progress tracking

Each step in `docs/plan-of-action.md` has a checkbox:
- `[ ]` not started
- `[X]` implemented
- `[✔]` tested and confirmed passing with `pytest -v`

Mark `[X]` when a step's code is written. Mark `[✔]` only after its tests
pass. Do not tick a box for work that has not been run.

## Layout

- `app/main.py`: FastAPI app, routes, Pydantic schemas. No business rules here.
- `app/enrollment_service.py`: business rules, ID generation, CSV read/write.
- `tests/test_enrollments.py`: all tests.
- `tests/data/enrollments.csv`: the fixed rows the tests are written against.
- `data/enrollments.csv`: the real data. The app changes it in normal use, so
  tests must never modify it or depend on its contents.

## Conventions

- Tests run against a temporary copy of `tests/data/enrollments.csv`, created
  per test.
- Build in the order given in the plan: storage, then reads, then writes,
  then schemas, routes, business rules. Write each step's tests with it.
- IDs are UUIDv1 encoded as 22-character unpadded URL-safe Base64, treated as
  opaque strings.
- The CSV header must always be written, even when no rows remain.
- Dependencies come from `requirements.txt` at the repository root
  (`../../requirements.txt`). Do not create a requirements file in this
  project.

## Running

From this folder:

```
pytest -v
uvicorn app.main:app --reload
```

Swagger UI is at `/docs`.

## Working style

- Keep changes to the scope of the current plan step.
- Do not commit unless asked.
- Report test results as they are, including failures.
