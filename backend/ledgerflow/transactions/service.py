from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ledgerflow.transactions.models import DeduplicatedTransaction, Transaction


def _owned_bills(user_id: int):
    return select(DeduplicatedTransaction).where(DeduplicatedTransaction.user_id == user_id)


def _visible_bills(user_id: int):
    return _owned_bills(user_id).where(DeduplicatedTransaction.is_deleted.is_(False))


def list_transactions(session: Session, user_id: int) -> list[DeduplicatedTransaction]:
    query = _visible_bills(user_id).order_by(
        DeduplicatedTransaction.transaction_time.desc(),
        DeduplicatedTransaction.id.desc(),
    )
    return list(session.scalars(query))


def visible_bills_in_period(
    user_id: int,
    start_date: date | None,
    end_date: date | None,
    payment_platform: str | None,
):
    bill = DeduplicatedTransaction
    filters = []
    # 导入时已校验固定格式 YYYY-MM-DD HH:mm:ss，可按字符串比较时间。
    if start_date:
        filters.append(bill.transaction_time >= f"{start_date} 00:00:00")
    if end_date:
        filters.append(bill.transaction_time <= f"{end_date} 23:59:59")
    if payment_platform:
        filters.append(bill.payment_platform == payment_platform)

    return _visible_bills(user_id).where(*filters)


def list_bills(
    session: Session,
    user_id: int,
    *,
    page: int,
    page_size: int,
    start_date: date | None,
    end_date: date | None,
    payment_platform: str | None,
    category: str | None = None,
    direction: str | None = None,
) -> tuple[list[DeduplicatedTransaction], int]:
    bill = DeduplicatedTransaction
    query = visible_bills_in_period(user_id, start_date, end_date, payment_platform)
    if category:
        query = query.where(bill.category == category)
    if direction:
        query = query.where(bill.direction == direction)
    total = session.scalar(query.with_only_columns(func.count()))
    statement = (
        query.order_by(bill.transaction_time.desc(), bill.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return list(session.scalars(statement)), total or 0


def find_bill(session: Session, user_id: int, bill_id: int) -> DeduplicatedTransaction | None:
    return session.scalar(_visible_bills(user_id).where(DeduplicatedTransaction.id == bill_id))


def save_edit(session: Session, bill: DeduplicatedTransaction, changes: dict[str, str | None] | None) -> None:
    original = session.scalars(select(Transaction).where(
        Transaction.id == bill.original_id, Transaction.user_id == bill.user_id
    )).one()
    edited = set(bill.edited_fields)
    if changes is None:
        changes = {field: getattr(original, field) for field in edited}
    for field, value in changes.items():
        setattr(bill, field, value)
        if value == getattr(original, field):
            edited.discard(field)
        else:
            edited.add(field)
    bill.edited_fields = sorted(edited)
    bill.updated_at = datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(timespec="seconds")
    session.commit()


def delete_bill(session: Session, bill: DeduplicatedTransaction) -> None:
    bill.is_deleted = True
    bill.updated_at = datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(timespec="seconds")
    session.commit()


def list_trash(session: Session, user_id: int) -> list[DeduplicatedTransaction]:
    bill = DeduplicatedTransaction
    query = _owned_bills(user_id).where(bill.is_deleted.is_(True)).order_by(
        bill.updated_at.desc(), bill.id.desc()
    )
    return list(session.scalars(query))


def restore_bill(session: Session, user_id: int, bill_id: int) -> DeduplicatedTransaction | None:
    bill = session.scalar(_owned_bills(user_id).where(DeduplicatedTransaction.id == bill_id))
    if bill is None or not bill.is_deleted:
        return None
    bill.is_deleted = False
    bill.updated_at = datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(timespec="seconds")
    session.commit()
    return bill
