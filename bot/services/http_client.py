"""Shared async HTTP client with lightweight in-memory TTL cache."""

import time
from typing import Any

import aiohttp

HTTP_TIMEOUT = aiohttp.ClientTimeout(total=10)
USER_AGENT = "logistics-bot/2.0 (https://github.com/sla1derrr/logistics-bot)"


class TTLCache:
    def __init__(self, max_items: int = 512):
        self._store: dict[str, tuple[float, Any]] = {}
        self._max_items = max_items

    def get(self, key: str) -> Any | None:
        item = self._store.get(key)
        if not item:
            return None
        expires_at, value = item
        if time.monotonic() > expires_at:
            self._store.pop(key, None)
            return None
        return value

    def set(self, key: str, value: Any, ttl_seconds: float) -> None:
        if len(self._store) >= self._max_items:
            now = time.monotonic()
            expired = [k for k, (exp, _) in self._store.items() if exp <= now]
            for k in expired:
                self._store.pop(k, None)
            if len(self._store) >= self._max_items:
                # Drop oldest inserted key
                self._store.pop(next(iter(self._store)), None)
        self._store[key] = (time.monotonic() + ttl_seconds, value)


class HttpClientManager:
    def __init__(self):
        self._session: aiohttp.ClientSession | None = None
        self.cache = TTLCache(max_items=512)

    async def get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                timeout=HTTP_TIMEOUT,
                headers={"User-Agent": USER_AGENT},
            )
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
        self._session = None


http_manager = HttpClientManager()
