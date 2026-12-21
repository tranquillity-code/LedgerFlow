from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from ledgerflow.database import get_db
from ledgerflow.transactions import service

router = APIRouter(prefix="/api/transactions", tags=["transactions"])


class TransactionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    submitted_at: str
    transaction_time: str
    amount: str
    direction: str
    transaction_type: str | None
    category: str
    counterparty: str
    description: str | None
    merchant_name: str | None
    payment_platform: str
    account: str
    transaction_no: str | None
    note: str | None
    summary: str | None
    memo: str | None


class TransactionList(BaseModel):
    items: list[TransactionRead]
    total: int


@router.get("", response_model=TransactionList)
def get_transactions(db: Session = Depends(get_db)) -> TransactionList:
    items = service.list_transactions(db)
    return TransactionList(
        items=[TransactionRead.model_validate(item) for item in items],
        total=len(items),
    )
