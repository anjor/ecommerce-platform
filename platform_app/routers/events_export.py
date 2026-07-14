"""Read-only access to the event feed for fraud-detection consumers."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_session
from ..models import Event

router = APIRouter(tags=["events"])


@router.get("/events")
def list_events(
    request: Request,
    limit: int = 200,
    action: str | None = None,
    db: Session = Depends(get_session),
):
    """Return recent events, newest first. Filter by action if given.

    Marked as a system read so the detector polling this endpoint doesn't
    pollute the very feed it is analysing.
    """
    request.state.event_action = "system_read"
    query = select(Event).order_by(Event.created_at.desc()).limit(limit)
    if action:
        query = select(Event).where(Event.action == action).order_by(
            Event.created_at.desc()
        ).limit(limit)
    events = db.scalars(query).all()
    return [
        {
            "id": e.id,
            "created_at": e.created_at.isoformat(),
            "session_id": e.session_id,
            "user_id": e.user_id,
            "action": e.action,
            "method": e.method,
            "path": e.path,
            "status_code": e.status_code,
            "ip_address": e.ip_address,
            "user_agent": e.user_agent,
            "device_fingerprint": e.device_fingerprint,
            "latency_ms": e.latency_ms,
            "metadata": e.event_metadata,
        }
        for e in events
    ]
