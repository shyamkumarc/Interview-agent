"""Anthropic SDK wrapper with rate limiting and retry."""

from __future__ import annotations

import json
import os
from typing import Literal

import anthropic
from tenacity import retry, stop_after_attempt, wait_exponential

from job_agent.utils.rate_limiter import RateLimiter

_DEFAULT_MODEL = "claude-sonnet-4-6"
_HAIKU_MODEL = "claude-haiku-4-5-20251001"


class ClaudeClient:
    def __init__(self, api_key: str | None = None):
        resolved_key = api_key or os.environ.get("ANTHROPIC_API_KEY", "")
        self._client = anthropic.AsyncAnthropic(api_key=resolved_key or None)
        self._rate_limiter = RateLimiter(requests_per_minute=40)

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=16))
    async def complete(
        self,
        prompt: str,
        system: str = "",
        model: str = _DEFAULT_MODEL,
        max_tokens: int = 4096,
        response_format: Literal["text", "json"] = "text",
    ) -> str:
        """Send a message and return the text response."""
        await self._rate_limiter.acquire()

        sys_prompt = system
        if response_format == "json":
            sys_prompt = (sys_prompt + "\n\nRespond with valid JSON only. No markdown, no explanation.").strip()

        messages = [{"role": "user", "content": prompt}]

        response = await self._client.messages.create(
            model=model,
            max_tokens=max_tokens,
            system=sys_prompt,
            messages=messages,
        )
        text = response.content[0].text

        if response_format == "json":
            # Validate it's parseable JSON before returning
            json.loads(text)

        return text
