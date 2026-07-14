"""The Persona base class — the extension point for the whole testbed.

A persona scripts one session's worth of behaviour against the API. Subclass it,
implement `run`, and set `label` to the ground-truth class ("legit" or a specific
fraud type). The runner records that label alongside a session id, so any detector
built later can be scored against known truth.

To add a new fraud scenario, add a module here, subclass Persona, and register it
in the runner's PERSONAS map. That's the whole workflow.
"""
from __future__ import annotations

import abc

from ..client import ApiClient


class Persona(abc.ABC):
    #: Ground-truth label for sessions this persona produces.
    label: str = "legit"

    def __init__(self, base_url: str, seed: int):
        # `seed` lets each persona instance vary deterministically (which user,
        # which cards) without importing a global RNG — reproducible runs.
        self.base_url = base_url
        self.seed = seed

    @abc.abstractmethod
    async def run(self, client: ApiClient) -> dict:
        """Drive one session. Return a small summary dict for logging."""

    def new_client(self, user_agent: str, device_fingerprint: str) -> ApiClient:
        return ApiClient(
            self.base_url,
            user_agent=user_agent,
            device_fingerprint=device_fingerprint,
        )
