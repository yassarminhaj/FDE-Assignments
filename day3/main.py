"""FastAPI routes for invoice lookups."""

from fastapi import FastAPI, HTTPException, status

from .models import Invoice, InvoiceAddress
from .services import create_invoice, get_address_by_invoice_id

app = FastAPI(title="Invoice API")


@app.post("/invoices", response_model=Invoice, status_code=status.HTTP_201_CREATED)
def post_invoice(invoice: Invoice) -> Invoice:
    try:
        return create_invoice(invoice)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error


@app.get("/invoices/{invoice_id}/address", response_model=InvoiceAddress)
def get_invoice_address(invoice_id: str) -> InvoiceAddress:
    address = get_address_by_invoice_id(invoice_id)
    if address is None:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return address
