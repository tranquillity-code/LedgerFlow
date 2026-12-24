from __future__ import annotations

from sqlalchemy import JSON, Boolean, CheckConstraint, ForeignKey, Integer, Text, false
from sqlalchemy.orm import Mapped, mapped_column

from ledgerflow.database import Base


class TransactionFields:
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # 仅升级前已有、尚未绑定账号的账单允许为空。
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    submitted_at: Mapped[str] = mapped_column(Text, nullable=False)
    transaction_time: Mapped[str] = mapped_column(Text, nullable=False)
    amount: Mapped[str] = mapped_column(Text, nullable=False)
    direction: Mapped[str] = mapped_column(Text, nullable=False)
    transaction_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(Text, nullable=False)
    counterparty: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    merchant_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    payment_platform: Mapped[str] = mapped_column(Text, nullable=False)
    account: Mapped[str] = mapped_column(Text, nullable=False)
    transaction_no: Mapped[str | None] = mapped_column(Text, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    memo: Mapped[str | None] = mapped_column(Text, nullable=True)


class Transaction(TransactionFields, Base):
    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint(
            "direction IN ('收入', '支出')",
            name="ck_transactions_direction",
        ),
        {"sqlite_autoincrement": True},
    )


class DeduplicatedTransaction(TransactionFields, Base):
    __tablename__ = "deduplicated_transactions"
    __table_args__ = (
        CheckConstraint(
            "direction IN ('收入', '支出')",
            name="ck_deduplicated_transactions_direction",
        ),
        {"sqlite_autoincrement": True},
    )

    original_id: Mapped[int] = mapped_column(ForeignKey("transactions.id"), unique=True, index=True, sort_order=-1)
    is_deleted: Mapped[bool] = mapped_column(Boolean, server_default=false())
    edited_fields: Mapped[list[str]] = mapped_column(JSON, server_default="[]")
    updated_at: Mapped[str | None] = mapped_column(Text)
