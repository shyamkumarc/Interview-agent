"""Workday extractor — Playwright-based (no public API)."""

from __future__ import annotations

import re
from datetime import datetime

from job_agent.scraper.extractors.base import BaseExtractor
from job_agent.scraper.models import JobListing
from job_agent.utils.rate_limiter import RateLimiter


class WorkdayExtractor(BaseExtractor):
    def __init__(self, page, rate_limiter: RateLimiter | None = None):
        super().__init__(rate_limiter)
        self.page = page

    async def extract_listings(self, org: dict, max_jobs: int = 50) -> list[JobListing]:
        await self.page.goto(org["career_url"], wait_until="networkidle", timeout=30000)
        await self.rate_limiter.acquire()

        jobs = []
        seen_urls: set[str] = set()

        while len(jobs) < max_jobs:
            # Collect all job posting links on current page
            links = await self.page.query_selector_all("a[data-automation-id='jobTitle'], li[class*='job-posting'] a")
            for link in links:
                href = await link.get_attribute("href")
                text = await link.inner_text()
                if href and href not in seen_urls:
                    seen_urls.add(href)
                    full_url = href if href.startswith("http") else f"https://{org['career_url'].split('/')[2]}{href}"
                    jobs.append(
                        JobListing(
                            org_name=org["name"],
                            title=text.strip(),
                            url=full_url,
                            ats_system="workday",
                            scraped_at=datetime.utcnow(),
                        )
                    )

            # Try load-more button
            load_more = await self.page.query_selector("button[data-automation-id='loadMoreButton']")
            if load_more and len(jobs) < max_jobs:
                await load_more.click()
                await self.page.wait_for_load_state("networkidle")
                await self.rate_limiter.acquire()
            else:
                break

        # Fetch descriptions for each job
        for job in jobs[:max_jobs]:
            try:
                await self.rate_limiter.acquire()
                await self.page.goto(job.url, wait_until="networkidle", timeout=20000)
                content = await self.page.inner_text("div[data-automation-id='job-posting-details'], main, article")
                job.description = re.sub(r"\s+", " ", content).strip()
            except Exception:
                pass

        return jobs[:max_jobs]
