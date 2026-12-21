from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import datetime
from decimal import Decimal, InvalidOperation

FIELD_NAMES = (
    "transaction_time",
    "amount",
    "direction",
    "transaction_type",
    "category",
    "counterparty",
    "description",
    "merchant_name",
    "payment_platform",
    "account",
    "transaction_no",
    "note",
    "summary",
    "memo",
)
REQUIRED_FIELDS = (
    "transaction_time",
    "amount",
    "direction",
    "category",
    "counterparty",
    "payment_platform",
    "account",
)
OPTIONAL_FIELDS = (
    "transaction_type",
    "description",
    "merchant_name",
    "transaction_no",
    "note",
    "summary",
    "memo",
)

_OPTIONAL_FIELD_SET = frozenset(OPTIONAL_FIELDS)
_TIME_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}")
_AMOUNT_PATTERN = re.compile(r"[0-9]+(?:\.[0-9]+)?")


def _is_valid_time(value: str) -> bool:
    if _TIME_PATTERN.fullmatch(value) is None:
        return False
    try:
        datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return False
    return True


def _is_positive_amount(value: str) -> bool:
    if _AMOUNT_PATTERN.fullmatch(value) is None:
        return False
    try:
        return Decimal(value) > 0
    except InvalidOperation:
        return False


def validate_row(
    values: Mapping[str, str],
    line_number: int,
) -> dict[str, str | None]:
    for field in REQUIRED_FIELDS:
        if not values[field].strip():
            raise ValueError(f"第 {line_number} 行：{field} 不能为空")

    if not _is_valid_time(values["transaction_time"]):
        raise ValueError(
            f"第 {line_number} 行：transaction_time 格式不正确，"
            "应为 YYYY-MM-DD HH:mm:ss"
        )

    if not _is_positive_amount(values["amount"]):
        raise ValueError(f"第 {line_number} 行：amount 必须为正数")

    if values["direction"] not in ("收入", "支出"):
        raise ValueError(f"第 {line_number} 行：direction 只能是收入或支出")

    return {
        field: (
            None
            if field in _OPTIONAL_FIELD_SET and values[field] == ""
            else values[field]
        )
        for field in FIELD_NAMES
    }
