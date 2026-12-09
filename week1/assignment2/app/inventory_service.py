"""Inventory business rules and CSV reading/writing logic."""

import base64
import csv
import os
import tempfile
import threading
import uuid
from contextlib import contextmanager
from decimal import Decimal, InvalidOperation
from pathlib import Path

# Location of the persistent CSV store. Tests replace this with a temporary copy.
CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "inventory.csv"

FIELDNAMES = ["product_id", "product_name", "category", "unit_price", "quantity", "reorder_level"]


class StorageError(Exception):
    """The CSV store could not be read or written. The API maps this to 500."""


class ProductNotFound(Exception):
    """No product has the requested ID. The API maps this to 404."""


class InsufficientStock(Exception):
    """A sale asked for more units than are in stock. The API maps this to 409."""


class DuplicateProductName(Exception):
    """The name already belongs to another product. The API maps this to 409."""


class StockRemains(Exception):
    """A product with stock cannot be deleted. The API maps this to 409."""


# --- Storage ----------------------------------------------------------------

# Guards every CSV access. FastAPI runs plain `def` routes in a thread pool, so
# without it two requests could read the same rows and the second save would
# drop the first one's change. Re-entrant so edit_rows can call read_all and
# write_all while holding it. Protects a single server process.
_csv_lock = threading.RLock()


def read_all() -> list[dict]:
    """Return every product row, with unit_price as Decimal and counts as int.

    Raises StorageError if the file cannot be read or holds malformed data.
    """
    try:
        with _csv_lock, open(CSV_PATH, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames != FIELDNAMES:
                raise StorageError(f"Unexpected CSV header: {reader.fieldnames}")
            rows = list(reader)
    except (OSError, UnicodeDecodeError, csv.Error) as e:
        raise StorageError(f"Could not read inventory CSV: {e}") from e
    for line, row in enumerate(rows, start=2):
        try:
            row["unit_price"] = Decimal(row["unit_price"])
            row["quantity"] = int(row["quantity"])
            row["reorder_level"] = int(row["reorder_level"])
        except (TypeError, ValueError, InvalidOperation) as e:
            raise StorageError(f"Invalid number on CSV line {line}: {e}") from e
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
        raise StorageError(f"Could not write inventory CSV: {e}") from e
    try:
        with os.fdopen(fd, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(rows)
        os.replace(tmp_name, CSV_PATH)
    except OSError as e:
        Path(tmp_name).unlink(missing_ok=True)
        raise StorageError(f"Could not write inventory CSV: {e}") from e
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise


@contextmanager
def edit_rows():
    """Read all rows, let the caller change them, then save them, under one lock.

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


# --- Business rules ---------------------------------------------------------


def is_low_stock(product: dict) -> bool:
    """Rule 9: a product is low stock when quantity <= reorder_level."""
    return product["quantity"] <= product["reorder_level"]


# --- Read operations --------------------------------------------------------


def list_products(category: str | None = None, low_stock: bool | None = None) -> list[dict]:
    """Return products matching every filter given (AND logic).

    category is an exact, case-insensitive match. low_stock=True keeps only
    low-stock products, False keeps only the rest. None applies no filter.
    """
    rows = read_all()
    if category is not None:
        wanted = category.casefold()
        rows = [r for r in rows if r["category"].casefold() == wanted]
    if low_stock is not None:
        rows = [r for r in rows if is_low_stock(r) == low_stock]
    return rows


def get_product(product_id: str) -> dict:
    """Return the product with this ID, or raise ProductNotFound."""
    for row in read_all():
        if row["product_id"] == product_id:
            return row
    raise ProductNotFound(product_id)


# --- Write operations -------------------------------------------------------
# Each one reads, changes and saves inside edit_rows, so the CSV is updated
# before the call returns and is left untouched if anything raises.
# Field validation is the schemas' job (app/main.py); the business rules that
# can reject a write (duplicate names, delete-only-at-zero) are added in step 9.

EDITABLE_FIELDS = ("product_name", "category", "unit_price", "quantity", "reorder_level")


def _find(rows: list[dict], product_id: str) -> dict:
    for row in rows:
        if row["product_id"] == product_id:
            return row
    raise ProductNotFound(product_id)


def _check_name_free(rows: list[dict], name: str, own_id: str | None = None) -> None:
    """Rule 8: raise DuplicateProductName if another product already has this name.

    The comparison ignores case. A product's own row is skipped, so it may keep
    its name or change only the case of it.
    """
    wanted = name.casefold()
    for row in rows:
        if row["product_id"] != own_id and row["product_name"].casefold() == wanted:
            raise DuplicateProductName(name)


def create_product(fields: dict) -> dict:
    """Add a product with a new server-generated ID and return it."""
    with edit_rows() as rows:
        _check_name_free(rows, fields["product_name"])
        product = {"product_id": generate_id(r["product_id"] for r in rows)}
        product.update({name: fields[name] for name in EDITABLE_FIELDS})
        rows.append(product)
    return product


def replace_product(product_id: str, fields: dict) -> dict:
    """Replace every editable field of a product. The ID is kept."""
    with edit_rows() as rows:
        product = _find(rows, product_id)
        _check_name_free(rows, fields["product_name"], own_id=product_id)
        product.update({name: fields[name] for name in EDITABLE_FIELDS})
    return product


def update_product(product_id: str, fields: dict) -> dict:
    """Change only the supplied editable fields; the others keep their values."""
    with edit_rows() as rows:
        product = _find(rows, product_id)
        if "product_name" in fields:
            _check_name_free(rows, fields["product_name"], own_id=product_id)
        product.update({name: value for name, value in fields.items() if name in EDITABLE_FIELDS})
    return product


def delete_product(product_id: str) -> None:
    """Remove a product from the CSV. Rule 12: only allowed when its quantity is 0."""
    with edit_rows() as rows:
        product = _find(rows, product_id)
        if product["quantity"] != 0:
            raise StockRemains(product_id)
        rows.remove(product)


def sell_product(product_id: str, quantity: int) -> dict:
    """Subtract a sale from stock and return the sale summary.

    Raises InsufficientStock, leaving the CSV unchanged, if quantity exceeds stock.
    """
    with edit_rows() as rows:
        product = _find(rows, product_id)
        if quantity > product["quantity"]:
            raise InsufficientStock(product_id)
        product["quantity"] -= quantity
    return {
        "product_id": product_id,
        "sold_quantity": quantity,
        "remaining_quantity": product["quantity"],
        "total_amount": quantity * product["unit_price"],
    }


def restock_product(product_id: str, quantity: int) -> dict:
    """Add units to stock (never replacing it) and return the restock summary."""
    with edit_rows() as rows:
        product = _find(rows, product_id)
        product["quantity"] += quantity
    return {"product_id": product_id, "added_quantity": quantity, "new_quantity": product["quantity"]}
