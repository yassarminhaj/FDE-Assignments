from typing import Optional

from pydantic import BaseModel, Field


class AmazonProductListing(BaseModel):
    product_id: int
    amount: float
    quantity: int
    review_count: Optional[int] = Field(default=None, ge=1, le=5)
    description: str
