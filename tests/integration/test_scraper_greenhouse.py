"""Integration tests for Greenhouse extractor."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from job_agent.scraper.extractors.greenhouse import GreenhouseExtractor, _slug_from_url
from job_agent.scraper.models import JobListing


def test_slug_from_greenhouse_boards_url():
    assert _slug_from_url("https://boards.greenhouse.io/anthropic") == "anthropic"


def test_slug_from_generic_url():
    assert _slug_from_url("https://stripe.com/jobs") == "jobs"


@pytest.mark.asyncio
async def test_greenhouse_extractor_parses_api_response():
    """GreenhouseExtractor should parse Greenhouse API JSON into JobListings."""
    fake_response = {
        "jobs": [
            {
                "id": 1001,
                "title": "Senior ML Engineer",
                "absolute_url": "https://boards.greenhouse.io/anthropic/jobs/1001",
                "location": {"name": "San Francisco"},
                "offices": [{"name": "San Francisco, CA"}],
                "content": "<p>We are looking for a senior ML engineer.</p>",
            },
            {
                "id": 1002,
                "title": "Staff Engineer",
                "absolute_url": "https://boards.greenhouse.io/anthropic/jobs/1002",
                "location": {"name": "Remote"},
                "offices": [],
                "content": "<p>Staff engineer role for platform team.</p>",
            },
        ]
    }

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = fake_response
    mock_resp.raise_for_status = MagicMock()

    mock_client = AsyncMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(return_value=mock_resp)

    extractor = GreenhouseExtractor()
    extractor.rate_limiter.acquire = AsyncMock()

    org = {"name": "Anthropic", "career_url": "https://boards.greenhouse.io/anthropic"}

    with patch("job_agent.scraper.extractors.greenhouse.httpx.AsyncClient") as mock_httpx:
        mock_httpx.return_value = mock_client
        jobs = await extractor.extract_listings(org, max_jobs=10)

    assert len(jobs) == 2
    assert all(isinstance(j, JobListing) for j in jobs)
    assert jobs[0].title == "Senior ML Engineer"
    assert jobs[0].org_name == "Anthropic"
    assert jobs[0].ats_system == "greenhouse"
    assert "<p>" not in jobs[0].description  # HTML stripped


@pytest.mark.asyncio
async def test_greenhouse_extractor_handles_api_failure():
    """GreenhouseExtractor should return empty list on API error."""
    mock_client = AsyncMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(side_effect=Exception("Network error"))

    extractor = GreenhouseExtractor()
    extractor.rate_limiter.acquire = AsyncMock()

    org = {"name": "TestOrg", "career_url": "https://boards.greenhouse.io/testorg"}

    with patch("job_agent.scraper.extractors.greenhouse.httpx.AsyncClient") as mock_httpx:
        mock_httpx.return_value = mock_client
        jobs = await extractor.extract_listings(org)

    assert jobs == []
