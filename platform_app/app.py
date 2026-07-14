"""FastAPI application factory.

Wires the routers, the telemetry middleware, and database initialisation together.
Import `app` for uvicorn (`uvicorn platform_app.app:app`), or call `create_app`
in tests to build an isolated instance.
"""
from __future__ import annotations

from fastapi import FastAPI

from .database import init_db
from .events import EventLoggingMiddleware
from .routers import auth, catalog, checkout, events_export


def create_app() -> FastAPI:
    app = FastAPI(title="E-commerce Fraud-Detection Testbed")
    app.add_middleware(EventLoggingMiddleware)

    app.include_router(auth.router)
    app.include_router(catalog.router)
    app.include_router(checkout.router)
    app.include_router(events_export.router)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    return app


init_db()
app = create_app()
