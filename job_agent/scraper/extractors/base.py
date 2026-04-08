"""Base extractor ABC."""

from __future__ import annotations

from abc import ABC, abstractmethod

from job_agent.scraper.models import JobListing
from job_agent.utils.rate_limiter import RateLimiter


class BaseExtractor(ABC):
    def __init__(self, rate_limiter: RateLimiter | None = None):
        self.rate_limiter = rate_limiter or RateLimiter(requests_per_minute=20)

    @abstractmethod
    async def extract_listings(self, org: dict, max_jobs: int = 50) -> list[JobListing]:
        """Scrape and return job listings for the given org config dict."""
        ...
