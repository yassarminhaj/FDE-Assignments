"""Invoice data loading and lookup operations."""

import json
from pathlib import Path

from pydantic import TypeAdapter

from .models import Invoice, InvoiceAddress

INVOICES_PATH = Path(__file__).resolve().parent / "data" / "invoices.json"
_INVOICE_LIST = TypeAdapter(list[Invoice])


def read_json() -> list[Invoice]:
    with INVOICES_PATH.open(encoding="utf-8") as json_file:
        data = json.load(json_file)
    return _INVOICE_LIST.validate_python(data)


def get_address_by_invoice_id(invoice_id: str) -> InvoiceAddress | None:
    for invoice in read_json():
        if invoice.invoice_id == invoice_id:
            return invoice.address
    return None

