"""Unit tests for job scorer."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock

import pytest

from job_agent.ai.scorer import score_batch, score_job
from job_agent.scraper.models import JobListing, ScoredJob


@pytest.mark.asyncio
async def test_score_job_returns_scored_job(mock_claude, sample_resume, sample_job):
    """score_job should parse Claude's JSON response into a ScoredJob."""
    mock_claude.complete = AsyncMock(return_value=json.dumps({
        "score": 85,
        "reasoning": "Strong Python and FastAPI match. Candidate has distributed systems experience.",
        "matching_skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
        "gaps": ["Go"],
    }))

    result = await score_job(sample_job, sample_resume, mock_claude)

    assert isinstance(result, ScoredJob)
    assert result.score == 85
    assert "Python" in result.matching_skills
    assert result.reasoning != ""


@pytest.mark.asyncio
async def test_score_job_handles_bad_response(mock_claude, sample_resume, sample_job):
    """score_job should return score=0 if Claude returns invalid JSON."""
    mock_claude.complete = AsyncMock(side_effect=Exception("rate limited"))

    result = await score_job(sample_job, sample_resume, mock_claude)

    assert result.score == 0
    assert result.job.id == sample_job.id


@pytest.mark.asyncio
async def test_score_batch_filters_below_threshold(mock_claude, sample_resume):
    """score_batch should only return jobs at or above the threshold."""
    jobs = [
        JobListing(org_name="A", title="Senior Engineer", url="https://a.com/1", description="Python role"),
        JobListing(org_name="B", title="Accountant", url="https://b.com/1", description="Accounting role"),
        JobListing(org_name="C", title="Staff Engineer", url="https://c.com/1", description="Python systems role"),
    ]

    scores = [75, 30, 82]
    call_count = 0

    async def fake_complete(prompt, **kwargs):
        nonlocal call_count
        score = scores[call_count % len(scores)]
        call_count += 1
        return json.dumps({
            "score": score,
            "reasoning": "Test reasoning",
            "matching_skills": ["Python"],
            "gaps": [],
        })

    mock_claude.complete = fake_complete

    results = await score_batch(jobs, sample_resume, mock_claude, threshold=60)

    assert len(results) == 2
    assert all(r.score >= 60 for r in results)


@pytest.mark.asyncio
async def test_score_batch_empty_jobs(mock_claude, sample_resume):
    """score_batch with empty list should return empty list."""
    results = await score_batch([], sample_resume, mock_claude, threshold=60)
    assert results == []
