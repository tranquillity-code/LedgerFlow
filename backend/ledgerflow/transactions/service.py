from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ledgerflow.transactions.models import DeduplicatedTransaction, Transaction


def _visible_bills():
    return select(DeduplicatedTransaction).where(DeduplicatedTransaction.is_deleted.is_(False))


def _ordered_bills():
    return _visible_bills().order_by(
        DeduplicatedTransaction.transaction_time.desc(),
        DeduplicatedTransaction.id.desc(),
    )


def list_transactions(session: Session) -> list[DeduplicatedTransaction]:
    return list(session.scalars(_ordered_bills()))


def list_bills(
    session: Session,
    *,
    page: int,
    page_size: int,
    start_date: date | None,
    end_date: date | None,
    payment_platform: str | None,
) -> tuple[list[DeduplicatedTransaction], int]:
    bill = DeduplicatedTransaction
    filters = []
    # 导入时已校验固定格式 YYYY-MM-DD HH:mm:ss，可按字符串比较时间。
    if start_date:
        filters.append(bill.transaction_time >= f"{start_date} 00:00:00")
    if end_date:
        filters.append(bill.transaction_time <= f"{end_date} 23:59:59")
    if payment_platform:
        filters.append(bill.payment_platform == payment_platform)

    total = session.scalar(_visible_bills().with_only_columns(func.count()).where(*filters))
    statement = (
        _ordered_bills()
        .where(*filters)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return list(session.scalars(statement)), total or 0


def find_bill(session: Session, bill_id: int) -> DeduplicatedTransaction | None:
    return session.scalar(_visible_bills().where(DeduplicatedTransaction.id == bill_id))


def save_edit(session: Session, bill: DeduplicatedTransaction, changes: dict[str, str | None] | None) -> None:
    original = session.get(Transaction, bill.original_id)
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


def list_trash(session: Session) -> list[DeduplicatedTransaction]:
    bill = DeduplicatedTransaction
    query = select(bill).where(bill.is_deleted.is_(True)).order_by(
        bill.updated_at.desc(), bill.id.desc()
    )
    return list(session.scalars(query))


def restore_bill(session: Session, bill_id: int) -> DeduplicatedTransaction | None:
    bill = session.get(DeduplicatedTransaction, bill_id)
    if bill is None or not bill.is_deleted:
        return None
    bill.is_deleted = False
    bill.updated_at = datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(timespec="seconds")
    session.commit()
    return bill
