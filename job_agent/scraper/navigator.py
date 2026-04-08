"""ATS system detection from career page URL and page metadata."""

from __future__ import annotations

from urllib.parse import urlparse

_ATS_URL_PATTERNS = {
    "greenhouse": ["greenhouse.io", "boards.greenhouse.io"],
    "lever": ["lever.co", "jobs.lever.co"],
    "workday": ["myworkdayjobs.com", "workday.com"],
    "icims": ["icims.com"],
    "smartrecruiters": ["smartrecruiters.com"],
    "ashby": ["ashbyhq.com"],
}


def detect_ats(career_url: str, ats_hint: str = "auto") -> str:
    """Return ATS system name from URL patterns or explicit hint."""
    if ats_hint and ats_hint != "auto":
        return ats_hint

    hostname = urlparse(career_url).hostname or ""
    for ats, patterns in _ATS_URL_PATTERNS.items():
        if any(p in hostname for p in patterns):
            return ats

    return "generic"
