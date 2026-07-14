"""A thin async HTTP client for driving the platform API.

Each client instance represents one "device": it carries a stable user-agent and
device fingerprint, and (once logged in) a session token. Personas use it to act
like a real client would. IP address is set by the server from the socket, but
the fingerprint and user-agent are attacker-controllable headers on purpose — so
detectors can learn how easily those rotate.
"""
from __future__ import annotations

import httpx


class ApiClient:
    def __init__(
        self,
        base_url: str,
        *,
        user_agent: str,
        device_fingerprint: str,
        client: httpx.AsyncClient | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.user_agent = user_agent
        self.device_fingerprint = device_fingerprint
        self.session_id: str | None = None
        self._client = client or httpx.AsyncClient(timeout=10.0)
        self._owns_client = client is None

    def _headers(self) -> dict[str, str]:
        headers = {
            "user-agent": self.user_agent,
            "x-device-fingerprint": self.device_fingerprint,
        }
        if self.session_id:
            headers["x-session-id"] = self.session_id
        return headers

    async def post(self, path: str, json: dict) -> httpx.Response:
        return await self._client.post(
            f"{self.base_url}{path}", json=json, headers=self._headers()
        )

    async def get(self, path: str) -> httpx.Response:
        return await self._client.get(f"{self.base_url}{path}", headers=self._headers())

    async def register(self, email: str, password: str) -> httpx.Response:
        resp = await self.post("/register", {"email": email, "password": password})
        if resp.status_code == 200:
            self.session_id = resp.json()["session_id"]
        return resp

    async def login(self, email: str, password: str) -> httpx.Response:
        resp = await self.post("/login", {"email": email, "password": password})
        if resp.status_code == 200:
            self.session_id = resp.json()["session_id"]
        return resp

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()
