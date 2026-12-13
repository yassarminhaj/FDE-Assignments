"""Invoice data loading and lookup operations."""

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from pydantic import TypeAdapter

from .models import Invoice, InvoiceAddress

INVOICES_PATH = Path(__file__).resolve().parent / "data" / "invoices.json"
_INVOICE_LIST = TypeAdapter(list[Invoice])


def read_json() -> list[Invoice]:
    with INVOICES_PATH.open(encoding="utf-8") as json_file:
        data = json.load(json_file)
    return _INVOICE_LIST.validate_python(data)


def create_invoice(invoice_data: Invoice | dict[str, object]) -> Invoice:
    invoice = Invoice.model_validate(invoice_data)
    invoices = read_json()
    if any(existing.invoice_id == invoice.invoice_id for existing in invoices):
        raise ValueError(f"Invoice ID {invoice.invoice_id!r} already exists.")

    invoices.append(invoice)
    temporary_path: Path | None = None
    try:
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=INVOICES_PATH.parent,
            delete=False,
        ) as json_file:
            temporary_path = Path(json_file.name)
            json.dump(
                [existing.model_dump(mode="json") for existing in invoices],
                json_file,
                indent=2,
            )
            json_file.write("\n")
        os.replace(temporary_path, INVOICES_PATH)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)

    return invoice


def get_address_by_invoice_id(invoice_id: str) -> InvoiceAddress | None:
    for invoice in read_json():
        if invoice.invoice_id == invoice_id:
            return invoice.address
    return None

