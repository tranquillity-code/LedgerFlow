from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ledgerflow.auth import CurrentUserId
from ledgerflow.bill_import.service import ImportResult, import_bill
from ledgerflow.database import get_db

router = APIRouter(prefix="/api/bills", tags=["账单导入"])


@router.post("/import", response_model=ImportResult, summary="上传 CSV 账单并自动去重")
async def import_bill_file(
    user_id: CurrentUserId,
    file: UploadFile = File(..., description="选择统一格式的 UTF-8 编码 CSV 账单文件。"),
    db: Session = Depends(get_db),
) -> ImportResult:
    """逐行校验，跳过不合格的记录。返回新增、重复、更新、失败条数及失败行号和原因。"""
    filename = file.filename or ""
    if Path(filename).suffix.lower() != ".csv":
        raise HTTPException(status_code=422, detail="仅支持 CSV 文件")

    content = await file.read()
    try:
        return import_bill(db, user_id, content)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
