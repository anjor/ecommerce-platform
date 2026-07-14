"""Runtime configuration for the platform.

Everything is overridable via environment variables so the test suite and the
simulator can point at throwaway databases without touching global state.
"""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str = os.environ.get("TESTBED_DATABASE_URL", "sqlite:///./testbed.db")
    # Where the middleware mirrors every event as newline-delimited JSON.
    event_log_path: str = os.environ.get("TESTBED_EVENT_LOG", "events.jsonl")


settings = Settings()
