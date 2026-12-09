# Inventory and Stock Management

## Purpose

An electronics store maintains products and stock levels. Products may be added, edited, restocked, sold, or removed. Stock must never become negative, and a product cannot be sold when there is insufficient stock.

## Project layout

```text
assignment2/
├── app/
│   ├── main.py
│   └── inventory_service.py
├── data/
│   └── inventory.csv
├── docs/
│   ├── api-business-rules.md
│   ├── change-log.md
│   ├── fix-journal.md          (created at the first code-review finding)
│   └── plan-of-action.md
├── tests/
│   ├── data/
│   │   └── inventory.csv
│   └── test_inventory.py
├── favicon.ico
├── CLAUDE.md
└── pytest.ini
```

- `app/main.py` — FastAPI application, HTTP routes, and Pydantic request and
  response schemas.
- `app/inventory_service.py` — Business rules and data reading and
  writing.
- `data/inventory.csv` — Persistent records.
- `tests/test_inventory.py` — Automated tests for API behavior and rules.
- `tests/data/inventory.csv` — Fixed test data. Each test runs
  against a temporary copy, so the tests neither depend on nor change the real
  data.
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
