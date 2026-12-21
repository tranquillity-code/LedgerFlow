from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ledgerflow.bill_import.service import ImportResult, import_bill
from ledgerflow.database import get_db

router = APIRouter(prefix="/api/bills", tags=["bill-import"])


@router.post("/import", response_model=ImportResult)
async def import_bill_file(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> ImportResult:
    filename = file.filename or ""
    if Path(filename).suffix.lower() != ".csv":
        raise HTTPException(status_code=422, detail="仅支持 CSV 文件")

    content = await file.read()
    try:
        return import_bill(db, content)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
