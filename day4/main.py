"""FastAPI routes for invoice management."""

from decimal import Decimal

from fastapi import FastAPI, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, ValidationError

if __package__:
    from . import services
    from .models import Address, Invoice, InvoiceStatus
else:
    from models import Address, Invoice, InvoiceStatus
    import services


class InvoicePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vendor_name: str | None = None
    amount: Decimal | None = None
    status: InvoiceStatus | None = None
    address: Address | None = None


app = FastAPI(title="Invoice API")


@app.post(
    "/invoices",
    response_model=Invoice,
    status_code=status.HTTP_201_CREATED,
)
def create_invoice(invoice: Invoice) -> Invoice:
    try:
        return services.create_invoice(invoice)
    except services.DuplicateInvoiceError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error),
        ) from error
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error),
        ) from error


@app.put("/invoices/{invoice_id}", response_model=Invoice)
def replace_invoice(invoice_id: str, invoice: Invoice) -> Invoice:
    if invoice.invoice_id != invoice_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invoice ID in the path must match the request body.",
        )
    try:
        return services.update_invoice(invoice_id, invoice)
    except LookupError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
    except ValidationError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=error.errors(),
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error),
        ) from error


@app.patch("/invoices/{invoice_id}", response_model=Invoice)
def patch_invoice(invoice_id: str, changes: InvoicePatch) -> Invoice:
    try:
        return services.update_invoice(
            invoice_id,
            changes.model_dump(exclude_unset=True),
        )
    except LookupError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
    except ValidationError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=error.errors(),
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error),
        ) from error


@app.delete(
    "/invoices/{invoice_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_invoice(invoice_id: str) -> Response:
    try:
        services.delete_invoice(invoice_id)
    except LookupError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error),
        ) from error
    return Response(status_code=status.HTTP_204_NO_CONTENT)