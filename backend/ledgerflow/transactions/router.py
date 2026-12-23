from __future__ import annotations

from datetime import date
from enum import Enum

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.json_schema import SkipJsonSchema
from sqlalchemy.orm import Session

from ledgerflow.database import get_db
from ledgerflow.transactions import service

router = APIRouter(prefix="/api")


class PaymentPlatform(str, Enum):
    WECHAT = "微信支付"
    ALIPAY = "支付宝"
    BANK = "银行卡"


class TransactionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    original_id: int
    edited_fields: list[str] = Field(description="已手动修改的字段，空列表表示未修改")
    updated_at: str | None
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


@router.get("/transactions", tags=["账单查询"], summary="查询全部去重后的账单")
def get_transactions(db: Session = Depends(get_db)) -> TransactionList:
    """按交易时间从新到旧返回全部去重账单及完整详情，不分页。"""
    items = service.list_transactions(db)
    return TransactionList(items=items, total=len(items))


class BillPage(TransactionList):
    page: int
    page_size: int


@router.get("/bills", tags=["账单查询"], summary="按日期和支付平台筛选账单（分页）")
def get_bills(
    page: int = Query(1, ge=1, le=2_147_483_647, description="页码，从第 1 页开始。"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数，默认 20 条，最多 100 条。"),
    start_date: date | None = Query(
        None, description="开始日期（含当天），格式 YYYY-MM-DD，例如 2026-01-01。留空不限起点。",
        examples=["2026-01-01"],
    ),
    end_date: date | None = Query(
        None, description="结束日期（含当天），格式 YYYY-MM-DD，例如 2026-01-31。留空不限终点。",
        examples=["2026-01-31"],
    ),
    payment_platform: PaymentPlatform | SkipJsonSchema[None] = Query(
        None, description="支付平台，留空查询全部平台。",
    ),
    db: Session = Depends(get_db),
) -> BillPage:
    """按交易时间倒序返回去重账单。日期和平台可单独使用或组合筛选。

    例如，查询 2026 年 1 月的微信账单，填写 `2026-01-01` 至 `2026-01-31`，选择「微信支付」。
    `total` 表示筛选后的总笔数，`items` 包含当前页每笔交易的完整详情。
    """
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=422, detail="开始日期不能晚于结束日期")
    items, total = service.list_bills(
        db, page=page, page_size=page_size, start_date=start_date,
        end_date=end_date, payment_platform=payment_platform.value if payment_platform else None,
    )
    return BillPage(items=items, total=total, page=page, page_size=page_size)


@router.get("/bills/trash", tags=["账单管理"], summary="查看回收站")
def get_trash(db: Session = Depends(get_db)) -> TransactionList:
    """仅返回已删除的账单，最近删除的排在前面。"""
    items = service.list_trash(db)
    return TransactionList(items=items, total=len(items))


@router.post("/bills/{bill_id}/restore", tags=["账单管理"], summary="从回收站恢复单笔账单")
def restore_bill(
    bill_id: int = Path(gt=0, le=2**63 - 1, description="回收站中的账单 id，非 original_id"),
    db: Session = Depends(get_db),
) -> TransactionRead:
    """让账单重新出现在正常查询中，保留删除前的手动修改。"""
    bill = service.restore_bill(db, bill_id)
    if bill is None:
        raise HTTPException(status_code=404, detail="回收站中没有该账单")
    return TransactionRead.model_validate(bill)


class BillEdit(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"examples": [{"category": "餐饮", "note": "工作午餐"}]},
    )
    category: str | None = Field(None, description="交易分类，不可为空")
    counterparty: str | None = Field(None, description="交易对方，不可为空")
    description: str | None = Field(None, description="商品描述，传 null 清空")
    note: str | None = Field(None, description="备注，传 null 清空")

    @field_validator("category", "counterparty")
    @classmethod
    def required_text(cls, value: str | None) -> str:
        if not value or not value.strip():
            raise ValueError("交易分类和交易对方不能为空")
        return value.strip()


def current_bill(
    bill_id: int = Path(gt=0, le=2**63 - 1, description="查询结果中的 id，非 original_id"),
    db: Session = Depends(get_db),
):
    bill = service.find_bill(db, bill_id)
    if bill is None:
        raise HTTPException(status_code=404, detail="账单不存在或已删除")
    return bill


@router.patch("/bills/{bill_id}", tags=["账单管理"], summary="修改账单或恢复原值")
def edit_bill(
    changes: BillEdit | None = None,
    restore: bool = Query(False, description="恢复所有手动修改的字段，启用时请清空请求体"),
    bill=Depends(current_bill),
    db: Session = Depends(get_db),
) -> TransactionRead:
    """修改仅影响去重账单的展示和统计，不改变原始流水。请先核对账单 ID。

    只提交需要修改的字段。重新导入时保留手动修改，返回的 edited_fields 列出修改标记。
    恢复操作使用当前关联的原始流水值。
    """
    fields = changes.model_dump(exclude_unset=True) if changes else {}
    if restore and fields:
        raise HTTPException(status_code=422, detail="恢复原值时请勿同时修改字段")
    if not restore and not fields:
        raise HTTPException(status_code=422, detail="请至少提供一个需要修改的字段")
    service.save_edit(db, bill, None if restore else fields)
    return TransactionRead.model_validate(bill)


@router.delete("/bills/{bill_id}", tags=["账单管理"], status_code=204, summary="删除单笔账单")
def delete_bill(bill=Depends(current_bill), db: Session = Depends(get_db)) -> None:
    """软删除后，两种查询均不再展示该账单。原始流水保留，重复导入不会自动恢复。"""
    service.delete_bill(db, bill)
