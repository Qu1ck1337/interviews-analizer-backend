from __future__ import annotations

import asyncio
import html
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.core.config import settings


class ExternalApiRateLimitError(Exception):
    pass


class ExternalApiResponseError(Exception):
    pass


@dataclass
class InMemoryRateLimiter:
    max_calls: int
    period_sec: int = 60
    _events: deque[float] = field(default_factory=deque, init=False, repr=False)
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock, init=False, repr=False)

    async def acquire(self) -> None:
        async with self._lock:
            now = time.monotonic()
            while self._events and now - self._events[0] >= self.period_sec:
                self._events.popleft()
            if len(self._events) >= max(1, self.max_calls):
                raise ExternalApiRateLimitError("External API rate limit reached")
            self._events.append(now)


@dataclass
class LearningResourcesClient:
    limiter: InMemoryRateLimiter

    @retry(
        stop=stop_after_attempt(max(1, settings.external_api_retry_attempts)),
        wait=wait_exponential(multiplier=0.25, min=0.25, max=2),
        retry=retry_if_exception_type(
            (
                httpx.TimeoutException,
                httpx.TransportError,
                ExternalApiResponseError,
            )
        ),
        reraise=True,
    )
    async def _search(self, *, topic: str, limit: int) -> list[dict[str, Any]]:
        endpoint = f"{str(settings.stackexchange_api_base_url).rstrip('/')}/search/advanced"
        params: dict[str, Any] = {
            "site": settings.stackexchange_site,
            "order": "desc",
            "sort": "votes",
            "q": topic,
            "accepted": True,
            "pagesize": min(max(limit, 1), 10),
        }
        if settings.stackexchange_api_key:
            params["key"] = settings.stackexchange_api_key

        timeout = httpx.Timeout(settings.external_api_timeout_sec)
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(endpoint, params=params)
            if response.status_code in {429, 500, 502, 503, 504}:
                raise ExternalApiResponseError(f"Temporary upstream error: {response.status_code}")
            response.raise_for_status()
            payload = response.json()

        raw_items = payload.get("items") if isinstance(payload, dict) else []
        if not isinstance(raw_items, list):
            return []

        results: list[dict[str, Any]] = []
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            title = html.unescape(str(item.get("title") or "")).strip()
            link = str(item.get("link") or "").strip()
            if not title or not link:
                continue
            results.append(
                {
                    "title": title,
                    "url": link,
                    "summary": f"Score: {int(item.get('score') or 0)} · Accepted: {'yes' if item.get('is_answered') else 'no'}",
                    "source": "stackexchange",
                    "tags": [str(tag) for tag in (item.get("tags") or [])][:5],
                }
            )
        return results

    async def fetch(self, *, topic: str, limit: int) -> list[dict[str, Any]]:
        await self.limiter.acquire()
        return await self._search(topic=topic, limit=limit)
