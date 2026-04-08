"""Token-bucket rate limiter for scraping and Claude API calls."""

from __future__ import annotations

import asyncio
import time


class RateLimiter:
    def __init__(self, requests_per_minute: int = 30):
        self._interval = 60.0 / requests_per_minute
        self._last = 0.0
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        async with self._lock:
            now = time.monotonic()
            wait = self._interval - (now - self._last)
            if wait > 0:
                await asyncio.sleep(wait)
            self._last = time.monotonic()

    def on_rate_limit(self) -> None:
        """Call when HTTP 429 received — doubles the interval."""
        self._interval = min(self._interval * 2, 60.0)
