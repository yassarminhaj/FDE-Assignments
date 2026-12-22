from datetime import datetime
from typing import Literal

import pydantic
from pydantic import Field, field_validator, model_validator


class Invoice(pydantic.BaseModel):
    invoice_id: int = Field(..., gt=0, description="Required expense id")
    amount: float = Field(..., gt=0)
    date: str | None = None
    status: Literal["UNPAID", "PAID"] = "UNPAID"
    product: Literal["Flights", "Hotels", "Visa", "Ancelleries"]

    @field_validator("date")
    @classmethod
    def validate_date(cls, value: str | None) -> str | None:
        if value is None:
            return value

        parsed_date = datetime.strptime(value, "%d-%m-%Y")
        if parsed_date.strftime("%d-%m-%Y") != value:
            raise ValueError("date must use DD-MM-YYYY format")
        return value


class InvoiceUpdate(pydantic.BaseModel):
    amount: float | None = Field(default=None, gt=0)
    date: str | None = None
    status: Literal["UNPAID", "PAID"] | None = None
    product: Literal["Flights", "Hotels", "Visa", "Ancelleries"] | None = None

    @field_validator("date")
    @classmethod
    def validate_date(cls, value: str | None) -> str | None:
        return Invoice.validate_date(value)

    @model_validator(mode="after")
    def reject_null_non_nullable_fields(self):
        for field_name in ("amount", "status", "product"):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null")
        return self
