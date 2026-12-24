from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from ledgerflow.auth import router as auth_router
from ledgerflow.bill_import.router import router as bill_import_router
from ledgerflow.transactions.router import router as transactions_router


def create_app() -> FastAPI:
    app = FastAPI(title="LedgerFlow API", version="0.1.0")

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        # 缺少字段时，默认校验错误可能包含整个请求体（含密码）。
        if request.scope["route"].path.startswith(auth_router.prefix + "/"):
            return JSONResponse(status_code=422, content={"detail": "请检查用户名和密码格式"})
        return await request_validation_exception_handler(request, exc)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(auth_router)
    app.include_router(bill_import_router)
    app.include_router(transactions_router)
    return app


app = create_app()
