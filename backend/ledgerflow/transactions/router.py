from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, field_validator
from pydantic.json_schema import SkipJsonSchema
from sqlalchemy.orm import Session

from ledgerflow.auth import CurrentUserId
from ledgerflow.database import get_db
from ledgerflow.transactions import service
from ledgerflow.transactions.dashboard import dashboard, periods

router = APIRouter(prefix="/api")


class PaymentPlatform(str, Enum):
    WECHAT = "微信支付"
    ALIPAY = "支付宝"
    BANK = "银行卡"


def check_calendar_date(value: str) -> str:
    # 避免 Pydantic 将数字输入当成 Unix 时间戳。
    if len(value) != 10 or value[4] != "-" or value[7] != "-":
        raise ValueError("日期格式应为 YYYY-MM-DD")
    return value


CalendarDate = Annotated[date, BeforeValidator(check_calendar_date)]


@router.get("/dashboard", tags=["财务看板"], summary="收支概览、趋势、分类、对比与排行")
def get_dashboard(
    user_id: CurrentUserId,
    month: str | None = Query(None, pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$", examples=["2026-01"]),
    year: int | None = Query(None, ge=2, le=9999, examples=[2026]),
    start_date: CalendarDate | None = Query(None, description="自定义区间起点 YYYY-MM-DD，含当天"),
    end_date: CalendarDate | None = Query(None, description="自定义区间终点 YYYY-MM-DD，含当天"),
    payment_platform: PaymentPlatform | SkipJsonSchema[None] = Query(None),
    db: Session = Depends(get_db),
) -> dict:
    """默认本月至今。月份与上月对比，年份与上年对比，当前月和年截至今天并对比上期同期。
    自定义日期与紧邻的前一等长区间比较，最长 3660 天。

    按账单现有收支方向统计，未特殊处理转账或退款。日均按区间自然日计算。
    daily 同时用于趋势与消费日历，monthly 用于月趋势。两项排行各取前十。
    金额字符串至少保留两位小数，均值和百分比四舍五入到两位。上期为零时变化率为 null。
    商户全称为空时使用交易对方。仅上期有支出的分类也返回，本期笔数为零、均值为 null。
    """
    try:
        dates = periods(month, year, start_date, end_date)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return dashboard(db, user_id, *dates, platform=payment_platform.value if payment_platform else None)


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
def get_transactions(user_id: CurrentUserId, db: Session = Depends(get_db)) -> TransactionList:
    """按交易时间从新到旧返回全部去重账单及完整详情，不分页。"""
    items = service.list_transactions(db, user_id)
    return TransactionList(items=items, total=len(items))


class BillPage(TransactionList):
    page: int
    page_size: int


@router.get("/bills", tags=["账单查询"], summary="按日期、平台、分类和收支方向筛选账单（分页）")
def get_bills(
    user_id: CurrentUserId,
    page: int = Query(1, ge=1, le=2_147_483_647, description="页码，从第 1 页开始。"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数，默认 20 条，最多 100 条。"),
    start_date: CalendarDate | None = Query(
        None, description="开始日期（含当天），格式 YYYY-MM-DD，例如 2026-01-01。留空不限起点。",
        examples=["2026-01-01"],
    ),
    end_date: CalendarDate | None = Query(
        None, description="结束日期（含当天），格式 YYYY-MM-DD，例如 2026-01-31。留空不限终点。",
        examples=["2026-01-31"],
    ),
    payment_platform: PaymentPlatform | SkipJsonSchema[None] = Query(
        None, description="支付平台，留空查询全部平台。",
    ),
    category: str | None = Query(None, min_length=1, description="精确匹配交易分类"),
    direction: Literal["收入", "支出"] | None = Query(None),
    db: Session = Depends(get_db),
) -> BillPage:
    """按交易时间倒序返回去重账单。日期和平台可单独使用或组合筛选。

    例如，查询 2026 年 1 月的微信账单，填写 `2026-01-01` 至 `2026-01-31`，选择「微信支付」。
    `total` 表示筛选后的总笔数，`items` 包含当前页每笔交易的完整详情。
    """
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=422, detail="开始日期不能晚于结束日期")
    items, total = service.list_bills(
        db, user_id, page=page, page_size=page_size, start_date=start_date,
        end_date=end_date, payment_platform=payment_platform.value if payment_platform else None,
        category=category, direction=direction,
    )
    return BillPage(items=items, total=total, page=page, page_size=page_size)


@router.get("/bills/trash", tags=["账单管理"], summary="查看回收站")
def get_trash(user_id: CurrentUserId, db: Session = Depends(get_db)) -> TransactionList:
    """仅返回已删除的账单，最近删除的排在前面。"""
    items = service.list_trash(db, user_id)
    return TransactionList(items=items, total=len(items))


@router.post("/bills/{bill_id}/restore", tags=["账单管理"], summary="从回收站恢复单笔账单")
def restore_bill(
    user_id: CurrentUserId,
    bill_id: int = Path(gt=0, le=2**63 - 1, description="回收站中的账单 id，非 original_id"),
    db: Session = Depends(get_db),
) -> TransactionRead:
    """让账单重新出现在正常查询中，保留删除前的手动修改。"""
    bill = service.restore_bill(db, user_id, bill_id)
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
    user_id: CurrentUserId,
    bill_id: int = Path(gt=0, le=2**63 - 1, description="查询结果中的 id，非 original_id"),
    db: Session = Depends(get_db),
):
    bill = service.find_bill(db, user_id, bill_id)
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
