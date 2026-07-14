"""Telemetry: middleware that records every request as an Event.

This is the single most important part of the testbed for fraud research. Every
HTTP request produces one structured row capturing who did what, from where, with
which device — the raw material any detector consumes. Rows are written both to
the `events` table (for SQL analysis) and appended to a JSONL file (for streaming
/ offline processing).

Handlers can attach extra context to `request.state.event_metadata` (a dict) and
set `request.state.event_action` to give the event a domain-meaningful name
(e.g. "checkout") instead of the raw path.
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from .config import settings
from .database import SessionLocal
from .models import Event
from .sessions import resolve


class EventLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # Defaults; handlers may override via request.state.
        request.state.event_metadata = {}
        request.state.event_action = None

        start = time.perf_counter()
        response = await call_next(request)
        latency_ms = (time.perf_counter() - start) * 1000.0

        session_id = request.headers.get("x-session-id")
        record = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "session_id": session_id,
            "user_id": resolve(session_id),
            "action": getattr(request.state, "event_action", None) or _default_action(request),
            "method": request.method,
            "path": request.url.path,
            "status_code": response.status_code,
            "ip_address": request.client.host if request.client else "0.0.0.0",
            "user_agent": request.headers.get("user-agent", ""),
            "device_fingerprint": request.headers.get("x-device-fingerprint"),
            "latency_ms": round(latency_ms, 2),
            "event_metadata": getattr(request.state, "event_metadata", {}) or {},
        }
        _persist(record)
        return response


def _default_action(request: Request) -> str:
    """Fallback action name derived from method + path when a handler sets none."""
    return f"{request.method} {request.url.path}"


def _persist(record: dict) -> None:
    # Write to the events table.
    session = SessionLocal()
    try:
        session.add(
            Event(
                created_at=datetime.fromisoformat(record["created_at"]).replace(tzinfo=None),
                session_id=record["session_id"],
                user_id=record["user_id"],
                action=record["action"],
                method=record["method"],
                path=record["path"],
                status_code=record["status_code"],
                ip_address=record["ip_address"],
                user_agent=record["user_agent"],
                device_fingerprint=record["device_fingerprint"],
                latency_ms=record["latency_ms"],
                event_metadata=record["event_metadata"],
            )
        )
        session.commit()
    finally:
        session.close()

    # Mirror to JSONL for streaming / offline consumers.
    with open(settings.event_log_path, "a") as fh:
        fh.write(json.dumps(record) + "\n")
