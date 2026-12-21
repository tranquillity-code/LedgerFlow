from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from ledgerflow.bill_import.router import router as bill_import_router
from ledgerflow.transactions.router import router as transactions_router


def create_app() -> FastAPI:
    app = FastAPI(title="LedgerFlow API", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(bill_import_router)
    app.include_router(transactions_router)
    return app


app = create_app()
