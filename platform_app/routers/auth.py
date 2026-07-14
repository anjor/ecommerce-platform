"""Authentication: register, login, logout.

Login tracks failed attempts per user (`failed_login_count`) and stamps
`last_login_at`. Both are useful account-takeover signals: a spike of failed
logins followed by a success, or a login from a new device/IP, is exactly the
kind of pattern a detector would flag.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_session
from ..models import User, utcnow
from ..schemas import LoginRequest, RegisterRequest, SessionResponse
from ..sessions import create_session

router = APIRouter(tags=["auth"])


@router.post("/register", response_model=SessionResponse)
def register(body: RegisterRequest, request: Request, db: Session = Depends(get_session)):
    request.state.event_action = "register"
    existing = db.scalar(select(User).where(User.email == body.email))
    if existing:
        raise HTTPException(status_code=409, detail="email already registered")
    user = User(email=body.email, password=body.password)
    db.add(user)
    db.commit()
    request.state.event_metadata = {"email": body.email}
    return SessionResponse(session_id=create_session(user.id), user_id=user.id)


@router.post("/login", response_model=SessionResponse)
def login(body: LoginRequest, request: Request, db: Session = Depends(get_session)):
    request.state.event_action = "login"
    user = db.scalar(select(User).where(User.email == body.email))
    if user is None or user.password != body.password:
        if user is not None:
            user.failed_login_count += 1
            db.commit()
        request.state.event_metadata = {"email": body.email, "outcome": "failed"}
        raise HTTPException(status_code=401, detail="invalid credentials")

    user.last_login_at = utcnow()
    db.commit()
    request.state.event_metadata = {
        "email": body.email,
        "outcome": "success",
        "failed_login_count": user.failed_login_count,
    }
    return SessionResponse(session_id=create_session(user.id), user_id=user.id)
