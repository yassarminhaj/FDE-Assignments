from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from psycopg.errors import UniqueViolation

from models import Invoice, InvoiceUpdate
from repository import add_invoice, delete_invoice, get_all_invoices, update_invoice

app = FastAPI()

# Allow the frontend (including a file:// page) to call this API during local development.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/invoices")
def read_invoices():
    return get_all_invoices()


@app.post("/invoices", response_model=Invoice, status_code=status.HTTP_201_CREATED)
def create_invoice(invoice: Invoice):
    try:
        add_invoice(invoice)
    except UniqueViolation:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Invoice already exists",
        )
    return invoice


@app.patch("/invoices/{invoice_id}")
def patch_invoice(invoice_id: int, updates: InvoiceUpdate):
    fields = updates.model_dump(exclude_unset=True)
    if not fields:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one invoice field must be provided",
        )

    if not update_invoice(invoice_id, updates=fields):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invoice not found",
        )

    return {"message": "Invoice updated successfully"}


@app.delete("/invoices/{invoice_id}")
def remove_invoice(invoice_id: int):
    if not delete_invoice(invoice_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invoice not found",
        )

    return {"message": "Invoice deleted successfully"}