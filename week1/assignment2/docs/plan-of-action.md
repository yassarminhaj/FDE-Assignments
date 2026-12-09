# Plan of Action: Inventory and Stock Management

## Status legend
- `[ ]` Not started
- `[X]` Implemented and completed
- `[✔]` Tested and confirmed passing (tests run with `pytest -v`)

Tests are added to `tests/test_inventory.py` before or alongside each step.
Run them from the `assignment2` folder.

## Setup
- [ ] **Step 1: Confirm dependencies**
  - Check that `requirements.txt` at the repository root
    (`../../requirements.txt`) includes FastAPI, Pydantic, pytest, and httpx.
  - Do not add a requirements file inside `assignment2`.
- [ ] **Step 2: Prepare the sample CSV**
  - Give the sample rows IDs in the chosen format. Keep the header row.
- [ ] **Step 3: Test fixture**
  - Each test runs against a fresh copy of the CSV in a temporary directory.
  - Tests never modify `data/inventory.csv`.

## Build
- [ ] **Step 4: Storage** (`app/inventory_service.py`)
  - Read all rows with `csv.DictReader` and convert types.
  - Write all rows with `csv.DictWriter`, always writing the header.
  - Generate a UUIDv1 `product_id` as 22-character URL-safe Base64.
  - Return 500 on a storage failure.
  - Tests: read the fixture, write and re-read, header kept after the last row is removed, ID is 22 characters and unique.
- [ ] **Step 5: Reads** (`app/main.py`, `app/inventory_service.py`)
  - `GET /products` with `category` and `low_stock` filters.
  - `GET /products/{product_id}`.
  - Tests: list all, category filter (case-insensitive), `low_stock=true`, `low_stock=false`, get one, get missing returns 404.
- [ ] **Step 6: Writes** (`app/inventory_service.py`)
  - Add, replace, update and delete rows, persisting to CSV before success.
  - Tests: each write is saved to the CSV, `PATCH` leaves unsupplied fields unchanged, `PUT` keeps `product_id`, missing product returns 404.
- [ ] **Step 7: Schemas** (`app/main.py`)
  - Pydantic models for create, `PUT`, `PATCH` (empty body rejected), sell, restock and their responses.
  - Strip spaces from `product_name` and `category`.
  - Tests: missing field, blank or space-only name, wrong type, price of 0 or with more than two decimals, negative quantity, empty `PATCH` body all return 422.
- [ ] **Step 8: Routes** (`app/main.py`)
  - `POST`, `PUT`, `PATCH`, `DELETE` on `/products`, plus `sell` and `restock`.
  - Serve `favicon.ico` at `/favicon.ico`.
  - Tests: success status for each route (201, 200, 200, 200, 204, 200, 200), sell response fields, restock response fields.

## Business rules
- [ ] **Step 9: Service rules** (`app/inventory_service.py`)
  - Duplicate `product_name`, case-insensitive, on create returns 409.
  - Duplicate `product_name` on `PUT` or `PATCH` against a different product returns 409.
  - Sale with quantity above stock returns 409 and leaves the CSV unchanged.
  - Restock adds to stock and does not replace it.
  - `DELETE` with `quantity` above 0 returns 409.
  - Stock can never become negative.
- [ ] **Step 10: Rule tests** (`tests/test_inventory.py`)
  - One test per rule in the previous step, checking the error code it returns.

## Verification
- [ ] **Step 11: Full run**
  - Run `pytest -v` and confirm every test passes.
  - Start the app and check the endpoints in `/docs` manually.
