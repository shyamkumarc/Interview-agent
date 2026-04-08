"""Greenhouse extractor — uses public JSON API, no browser needed."""

from __future__ import annotations

import re
from datetime import datetime
from urllib.parse import urlparse

import httpx

from job_agent.scraper.extractors.base import BaseExtractor
from job_agent.scraper.models import JobListing
from job_agent.utils.rate_limiter import RateLimiter

_API = "https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true"


def _slug_from_url(url: str) -> str:
    """Extract company slug from a Greenhouse career URL."""
    # e.g. https://boards.greenhouse.io/anthropic  → anthropic
    #      https://anthropic.com/careers            → try subdomain/path
    path = urlparse(url).path.strip("/")
    if path:
        return path.split("/")[-1]
    return urlparse(url).hostname.split(".")[0]


class GreenhouseExtractor(BaseExtractor):
    def __init__(self, rate_limiter: RateLimiter | None = None):
        super().__init__(rate_limiter)

    async def extract_listings(self, org: dict, max_jobs: int = 50) -> list[JobListing]:
        slug = _slug_from_url(org["career_url"])
        api_url = _API.format(slug=slug)

        await self.rate_limiter.acquire()
        async with httpx.AsyncClient(timeout=30) as client:
            try:
                resp = await client.get(api_url)
                if resp.status_code == 429:
                    self.rate_limiter.on_rate_limit()
                    return []
                resp.raise_for_status()
                data = resp.json()
            except Exception:
                return []

        jobs = []
        for item in data.get("jobs", [])[:max_jobs]:
            location = ""
            if item.get("offices"):
                location = item["offices"][0].get("name", "")
            elif item.get("location"):
                location = item["location"].get("name", "")

            description = item.get("content", "")
            # Strip HTML tags for plain text
            description = re.sub(r"<[^>]+>", " ", description).strip()

            jobs.append(
                JobListing(
                    org_name=org["name"],
                    title=item.get("title", ""),
                    url=item.get("absolute_url", ""),
                    location=location or None,
                    description=description,
                    ats_system="greenhouse",
                    scraped_at=datetime.utcnow(),
                )
            )
        return jobs
