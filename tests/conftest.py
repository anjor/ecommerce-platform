"""Test fixtures: an isolated app + client backed by a temp database.

Environment is pointed at a throwaway SQLite file and event log *before* the app
is imported, so every module binds to the test database. Each test re-seeds
(drop + create + seed) and clears sessions, giving full isolation without the
fragility of reloading modules.
"""
from __future__ import annotations

import os
import tempfile

# Must run before importing platform_app, since config reads env at import time.
_TMPDIR = tempfile.mkdtemp(prefix="testbed-")
os.environ["TESTBED_DATABASE_URL"] = f"sqlite:///{_TMPDIR}/test.db"
os.environ["TESTBED_EVENT_LOG"] = f"{_TMPDIR}/events.jsonl"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from platform_app import seed as seed_module  # noqa: E402
from platform_app.app import create_app  # noqa: E402
from platform_app.config import settings  # noqa: E402
from platform_app.sessions import clear as clear_sessions  # noqa: E402


@pytest.fixture
def client():
    seed_module.seed()  # drops, recreates, and seeds the schema
    clear_sessions()
    # Start each test with an empty event log so JSONL assertions are precise.
    open(settings.event_log_path, "w").close()

    test_client = TestClient(create_app())
    test_client.event_log = _EventLog(settings.event_log_path)
    return test_client


class _EventLog:
    """Tiny helper exposing the JSONL mirror to tests."""

    def __init__(self, path: str):
        self.path = path

    def read_text(self) -> str:
        with open(self.path) as fh:
            return fh.read()


def auth_headers(client, email="user1@example.com", password="password123"):
    resp = client.post("/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return {"x-session-id": resp.json()["session_id"]}
