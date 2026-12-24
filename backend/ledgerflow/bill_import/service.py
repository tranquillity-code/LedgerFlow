from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ledgerflow.bill_import.csv_reader import iter_csv_rows
from ledgerflow.bill_import.validators import validate_row
from ledgerflow.transactions.dedup import deduplicate
from ledgerflow.transactions.models import Transaction

SHANGHAI = ZoneInfo("Asia/Shanghai")


class ImportResult(BaseModel):
    success: int = Field(description="本次新增的去重交易数")
    duplicate: int = Field(description="本次被合并或跳过的重复流水数")
    updated: int = Field(description="本次补全单号或替换为支付平台记录的已有交易数")
    failed: int = Field(description="未通过校验的行数")
    errors: list[str]
    submitted_at: str = Field(exclude=True)


def _format_submitted_at(now: datetime | None) -> str:
    if now is None:
        now = datetime.now(SHANGHAI)
    elif now.tzinfo is not None:
        now = now.astimezone(SHANGHAI)
    return now.strftime("%Y-%m-%d %H:%M:%S")


def import_bill(
    session: Session,
    user_id: int,
    content: bytes,
    *,
    now: datetime | None = None,
) -> ImportResult:
    submitted_at = _format_submitted_at(now)
    errors: list[str] = []
    transactions = []
    for row in iter_csv_rows(content, errors=errors):
        try:
            values = validate_row(row.values, line_number=row.line_number)
        except ValueError as exc:
            errors.append(str(exc))
            continue
        transactions.append(Transaction(user_id=user_id, submitted_at=submitted_at, **values))

    success = updated = 0
    if transactions:
        try:
            session.add_all(transactions)
            session.flush()
            success, updated = deduplicate(session, user_id, {row.id for row in transactions})
            session.commit()
        except Exception:
            session.rollback()
            raise

    return ImportResult(
        success=success,
        duplicate=len(transactions) - success - updated,
        updated=updated,
        failed=len(errors),
        errors=errors,
        submitted_at=submitted_at,
    )
