"""Batch job scoring via Claude."""

from __future__ import annotations

import asyncio
import json

from job_agent.ai.client import ClaudeClient
from job_agent.ai.prompts import scoring as scoring_prompts
from job_agent.resume.models import ResumeData
from job_agent.scraper.models import JobListing, ScoredJob

_CONCURRENCY = 5  # Max parallel Claude calls


async def score_job(job: JobListing, resume: ResumeData, claude: ClaudeClient) -> ScoredJob:
    """Score a single job against a resume."""
    prompt = scoring_prompts.PROMPT_TEMPLATE.format(
        title=job.title,
        org_name=job.org_name,
        location=job.location or "Not specified",
        description=job.description[:6000],
        raw_text=resume.raw_text[:4000],
    )
    try:
        response = await claude.complete(
            prompt,
            system=scoring_prompts.SYSTEM,
            response_format="json",
        )
        data = json.loads(response)
        return ScoredJob(
            job=job,
            score=int(data.get("score", 0)),
            reasoning=data.get("reasoning", ""),
            matching_skills=data.get("matching_skills", []),
            gaps=data.get("gaps", []),
        )
    except Exception:
        return ScoredJob(job=job, score=0, reasoning="Scoring failed")


async def score_batch(
    jobs: list[JobListing],
    resume: ResumeData,
    claude: ClaudeClient,
    threshold: int = 60,
    progress_callback=None,
) -> list[ScoredJob]:
    """Score all jobs concurrently, return those at or above threshold."""
    semaphore = asyncio.Semaphore(_CONCURRENCY)
    results: list[ScoredJob] = []
    completed = 0

    async def _score_one(job: JobListing) -> ScoredJob:
        nonlocal completed
        async with semaphore:
            scored = await score_job(job, resume, claude)
            completed += 1
            if progress_callback:
                await progress_callback(completed, len(jobs), scored)
            return scored

    scored_jobs = await asyncio.gather(*[_score_one(j) for j in jobs])
    return [s for s in scored_jobs if s.score >= threshold]
