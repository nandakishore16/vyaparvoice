from __future__ import annotations

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class PrepareActionRequest(BaseModel):
    action_type: Literal["sale", "expense", "restock"]
    product_name: str | None = Field(
        default=None, max_length=150
    )
    quantity: Decimal | None = Field(
        default=None, gt=0, max_digits=14, decimal_places=3
    )
    amount_paise: int | None = Field(
        default=None, gt=0, le=10**12
    )
    description: str | None = Field(
        default=None, max_length=500
    )


class ConfirmActionRequest(BaseModel):
    confirmation_token: str = Field(
        min_length=20, max_length=128
    )
    idempotency_key: str = Field(
        min_length=8, max_length=128
    )
    confirmed: Literal[True]


class CancelActionRequest(BaseModel):
    confirmation_token: str = Field(
        min_length=20, max_length=128
    )
