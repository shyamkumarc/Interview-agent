"""Generic extractor — Claude-guided discovery for any career page."""

from __future__ import annotations

import json
import re
from datetime import datetime

from job_agent.scraper.extractors.base import BaseExtractor
from job_agent.scraper.models import JobListing
from job_agent.utils.rate_limiter import RateLimiter

_MAX_PAGE_CHARS = 12000  # Truncate page text sent to Claude


class GenericExtractor(BaseExtractor):
    def __init__(self, page, claude_client, rate_limiter: RateLimiter | None = None):
        super().__init__(rate_limiter)
        self.page = page
        self.claude = claude_client

    async def _get_page_text_and_links(self) -> tuple[str, list[dict]]:
        """Extract visible text and all links from the current page."""
        text = await self.page.inner_text("body")
        text = re.sub(r"\s+", " ", text).strip()

        links_raw = await self.page.evaluate("""
            () => Array.from(document.querySelectorAll('a[href]')).map(a => ({
                text: a.innerText.trim().slice(0, 120),
                href: a.href
            })).filter(l => l.text.length > 0)
        """)
        return text[:_MAX_PAGE_CHARS], links_raw

    async def _ask_claude_for_jobs(self, page_text: str, links: list[dict], base_url: str) -> list[dict]:
        system = (
            "You are a web scraping assistant. Given page content and links from a company careers page, "
            "identify all job listings. Return ONLY a JSON array of objects with keys: "
            "title (string), url (string), location (string or null), job_type (string or null)."
        )
        prompt = f"""Careers page URL: {base_url}

Page text (truncated):
{page_text}

All links on page (sample):
{json.dumps(links[:100], indent=2)}

Extract all job listings. Return only the JSON array."""

        try:
            response = await self.claude.complete(prompt, system=system, response_format="json", model="claude-haiku-4-5-20251001")
            data = json.loads(response)
            return data if isinstance(data, list) else []
        except Exception:
            return []

    async def _fetch_job_description(self, url: str) -> str:
        """Navigate to a job page and extract the description text."""
        try:
            await self.rate_limiter.acquire()
            await self.page.goto(url, wait_until="networkidle", timeout=20000)
            text = await self.page.inner_text("main, article, [class*='job'], [class*='description'], body")
            return re.sub(r"\s+", " ", text).strip()[:8000]
        except Exception:
            return ""

    async def extract_listings(self, org: dict, max_jobs: int = 50) -> list[JobListing]:
        await self.rate_limiter.acquire()
        await self.page.goto(org["career_url"], wait_until="networkidle", timeout=30000)

        page_text, links = await self._get_page_text_and_links()
        raw_jobs = await self._ask_claude_for_jobs(page_text, links, org["career_url"])

        jobs = []
        for item in raw_jobs[:max_jobs]:
            url = item.get("url", "")
            if not url:
                continue

            description = await self._fetch_job_description(url)

            jobs.append(
                JobListing(
                    org_name=org["name"],
                    title=item.get("title", ""),
                    url=url,
                    location=item.get("location") or None,
                    job_type=item.get("job_type") or None,
                    description=description,
                    ats_system="generic",
                    scraped_at=datetime.utcnow(),
                )
            )
        return jobs
