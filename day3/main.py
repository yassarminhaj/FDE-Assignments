"""FastAPI routes for invoice lookups."""

from fastapi import FastAPI, HTTPException

from .models import InvoiceAddress
from .services import get_address_by_invoice_id

app = FastAPI(title="Invoice API")


@app.get("/invoices/{invoice_id}/address", response_model=InvoiceAddress)
def get_invoice_address(invoice_id: str) -> InvoiceAddress:
    address = get_address_by_invoice_id(invoice_id)
    if address is None:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return address
