from __future__ import annotations

from pydantic import BaseModel


class Filters(BaseModel):
    keywords: list[str] = []
    locations: list[str] = []
    exclude_keywords: list[str] = []


class OrgConfigInput(BaseModel):
    """Org data as submitted from the UI (password in plaintext)."""

    name: str
    career_url: str
    ats_hint: str = "auto"  # auto | greenhouse | lever | workday | generic
    username: str = ""
    password: str = ""
    filters: Filters = Filters()


class AppSettings(BaseModel):
    match_threshold: int = 60
    max_jobs_per_org: int = 50
    claude_model: str = "claude-sonnet-4-6"
    delay_between_requests: float = 2.5
