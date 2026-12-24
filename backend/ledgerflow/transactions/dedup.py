"""从不可变的原始流水计算标准交易，仅同步发生变化的记录。"""
import re
from collections import defaultdict
from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ledgerflow.transactions.models import DeduplicatedTransaction, Transaction

CARD = re.compile(r"[（(]([0-9]{4})[）)]")
PART = re.compile(r"\s*付款\s*[¥￥]\s*([0-9]+(?:\.[0-9]+)?)")


def same_platform(rows: list[Transaction], merged_into: dict[int, int]) -> list[Transaction]:
    # 先处理有单号的记录，补全时直接选用有单号的原始行。
    numbered = {}
    groups = defaultdict(list)
    for row in rows:
        if row.transaction_no:
            numbered.setdefault((row.payment_platform, row.transaction_no), row)
    kept = list(numbered.values())
    for row in [*kept, *(r for r in rows if not r.transaction_no)]:
        key = (row.payment_platform, row.transaction_time, Decimal(row.amount),
               row.direction, row.account, row.counterparty)
        candidates = groups[key]
        if not row.transaction_no:
            match = next((
                other for other in candidates
                if row.payment_platform != "银行卡" or not row.memo
                or not other.memo or row.memo == other.memo
            ), None)
            if match is not None:
                merged_into[row.id] = match.id
                continue
            kept.append(row)
        candidates.append(row)
    return kept


def payment_key(row: Transaction):
    cards = list(CARD.finditer(row.account))
    if len(cards) != 1:
        return None
    card = cards[0]
    amount = Decimal(row.amount)
    if "+" in row.account or "＋" in row.account:
        part = PART.match(row.account, card.end())
        if not part:
            return None
        amount = Decimal(part[1])
    return card[1], amount, row.direction


def select_originals(rows: list[Transaction]) -> tuple[dict[int, Transaction], dict[int, int]]:
    # 记录被替换的原始 ID 指向哪一条，以区分本次新增和原有交易的信息更新。
    merged_into: dict[int, int] = {}
    unique = same_platform(rows, merged_into)
    result = {r.id: r for r in unique}
    banks = defaultdict(list)
    for row in unique:
        if row.payment_platform == "银行卡" and (key := payment_key(row)):
            banks[key].append(row)

    # 只消除双方均唯一的配对，避免一笔扣款覆盖多笔支付。
    matches = defaultdict(list)
    for row in unique:
        if row.payment_platform not in ("微信支付", "支付宝"):
            continue
        time = datetime.fromisoformat(row.transaction_time)
        window = 60 if row.category == "内部转账" else 10
        candidates = [
            bank.id for bank in banks.get(payment_key(row), ())
            if abs((datetime.fromisoformat(bank.transaction_time) - time).total_seconds()) <= window
        ]
        for bank_id in candidates:
            matches[bank_id].append(row.id if len(candidates) == 1 else None)
    for bank_id, payments in matches.items():
        if len(payments) == 1 and payments[0] is not None:
            merged_into[bank_id] = payments[0]
            del result[bank_id]
    return result, merged_into


def deduplicate(db: Session, user_id: int, batch_ids: set[int]) -> tuple[int, int]:
    """返回本批次的新增、更新笔数。由导入服务统一提交或回滚。"""
    rows = list(db.scalars(
        select(Transaction).where(Transaction.user_id == user_id).order_by(Transaction.id)
    ))
    selected, merged_into = select_originals(rows)
    existing_by_source = {
        item.original_id: item for item in db.scalars(
            select(DeduplicatedTransaction).where(DeduplicatedTransaction.user_id == user_id)
        )
    }
    # 先保留仍然有效的记录。历史记录因候选冲突重新出现时，不计入本批新增。
    unchanged = selected.keys() & existing_by_source.keys()
    for source_id in unchanged:
        del selected[source_id]
        del existing_by_source[source_id]

    replacements = {}
    for source_id, existing in existing_by_source.items():
        # 银行卡可能先补单号，再与支付平台合并。
        while source_id in merged_into:
            source_id = merged_into[source_id]
        if source_id in selected and source_id not in replacements:
            replacements[source_id] = existing
        else:
            db.delete(existing)

    for source_id, row in selected.items():
        target = replacements.get(source_id)
        if target is None:
            target = DeduplicatedTransaction()
            db.add(target)
        target.original_id = source_id
        for column in Transaction.__table__.columns:
            if column.name != "id" and column.name not in (target.edited_fields or []):
                setattr(target, column.name, getattr(row, column.name))

    updated = len(batch_ids.intersection(replacements))
    added = len(batch_ids.intersection(selected)) - updated
    return added, updated

