"""Shared FastAPI dependencies."""
from __future__ import annotations

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from .database import get_session
from .models import User
from .sessions import resolve


def current_user(
    x_session_id: str | None = Header(default=None),
    db: Session = Depends(get_session),
) -> User:
    """Resolve the authenticated user from the X-Session-Id header, or 401."""
    user_id = resolve(x_session_id)
    if user_id is None:
        raise HTTPException(status_code=401, detail="not authenticated")
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="unknown user")
    return user
