import pydantic
from pydantic import Field


class Expense(pydantic.BaseModel):
    id: int = Field(..., gt=0, description="Required expense id")
    amount: float = Field(..., gt=0)
    employee: str | None = None
    status: str = "PENDING"
    category: str = Field(..., min_length=1)


class ExpenseWithApproval(Expense):
    approval: str
