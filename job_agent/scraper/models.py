"""Scraper data models."""

from __future__ import annotations

import hashlib
from datetime import datetime

from pydantic import BaseModel, field_validator


class JobListing(BaseModel):
    id: str = ""  # SHA256(org_name + url) — set in extractor
    org_name: str
    title: str
    url: str
    location: str | None = None
    job_type: str | None = None  # full-time, contract, etc.
    description: str = ""
    requirements: list[str] = []
    ats_system: str | None = None
    scraped_at: datetime = datetime.utcnow()

    def model_post_init(self, __context) -> None:  # noqa: ANN001
        if not self.id:
            raw = f"{self.org_name}::{self.url}"
            self.id = hashlib.sha256(raw.encode()).hexdigest()[:16]


class ScoredJob(BaseModel):
    job: JobListing
    score: int  # 0-100
    reasoning: str
    matching_skills: list[str] = []
    gaps: list[str] = []
