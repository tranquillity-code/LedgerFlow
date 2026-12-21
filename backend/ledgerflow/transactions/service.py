from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ledgerflow.transactions.models import Transaction


def list_transactions(session: Session) -> list[Transaction]:
    statement = select(Transaction).order_by(
        Transaction.submitted_at.asc(),
        Transaction.id.asc(),
    )
    return list(session.scalars(statement).all())
