# Contains Pydantic models for validating invoice JSON data.
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class InvoiceAddress(BaseModel):
    model_config = ConfigDict(extra="forbid")

    street: str
    city: str
    state: str
    zip: str


class Invoice(BaseModel):
    model_config = ConfigDict(extra="forbid")

    invoice_id: str
    vendor_name: str
    amount: Decimal = Field(gt=0)
    status: Literal["PENDING", "PAID", "OVERDUE", "APPROVED"]
    address: InvoiceAddress

