"""In-memory session store.

Sessions map an opaque token to a user id. Kept in-process (a plain dict) because
the testbed runs as a single process and sessions are disposable — no need for a
persistent store. Clients pass the token back via the `X-Session-Id` header.
"""
from __future__ import annotations

import secrets

_sessions: dict[str, int] = {}


def create_session(user_id: int) -> str:
    token = secrets.token_hex(16)
    _sessions[token] = user_id
    return token


def resolve(token: str | None) -> int | None:
    if not token:
        return None
    return _sessions.get(token)


def clear() -> None:
    """Drop all sessions (used by tests for isolation)."""
    _sessions.clear()
