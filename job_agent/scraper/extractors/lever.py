"""Lever extractor — uses public JSON API, no browser needed."""

from __future__ import annotations

import re
from datetime import datetime
from urllib.parse import urlparse

import httpx

from job_agent.scraper.extractors.base import BaseExtractor
from job_agent.scraper.models import JobListing
from job_agent.utils.rate_limiter import RateLimiter

_API = "https://api.lever.co/v0/postings/{slug}?mode=json"


def _slug_from_url(url: str) -> str:
    # e.g. https://jobs.lever.co/anthropic → anthropic
    path = urlparse(url).path.strip("/")
    return path.split("/")[-1] if path else urlparse(url).hostname.split(".")[0]


class LeverExtractor(BaseExtractor):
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
        for item in (data if isinstance(data, list) else [])[:max_jobs]:
            location = item.get("categories", {}).get("location", "")
            description_parts = []
            for section in item.get("descriptionBody", {}).get("body", []):
                text = re.sub(r"<[^>]+>", " ", str(section)).strip()
                if text:
                    description_parts.append(text)
            description = "\n".join(description_parts)

            jobs.append(
                JobListing(
                    org_name=org["name"],
                    title=item.get("text", ""),
                    url=item.get("hostedUrl", ""),
                    location=location or None,
                    job_type=item.get("categories", {}).get("commitment"),
                    description=description,
                    ats_system="lever",
                    scraped_at=datetime.utcnow(),
                )
            )
        return jobs
