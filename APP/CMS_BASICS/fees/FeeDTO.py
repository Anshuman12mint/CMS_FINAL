from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class FeeWriteRequest(BaseModel):
    studentId: int | None = None
    amount: Decimal | None = None
    status: str | None = None
    dueDate: date | None = None


class FeeDTO(FeeWriteRequest):
    model_config = ConfigDict(from_attributes=True)

    feeId: int | None = None
