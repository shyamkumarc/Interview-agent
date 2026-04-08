"""ATS keyword extraction + resume rewriting via Claude."""

from __future__ import annotations

import json

from job_agent.ai.client import ClaudeClient
from job_agent.ai.prompts import tailoring as tailoring_prompts
from job_agent.resume.models import ResumeData
from job_agent.scraper.models import JobListing


async def tailor_resume(
    resume: ResumeData,
    job: JobListing,
    claude: ClaudeClient,
) -> ResumeData:
    """Return an ATS-optimized version of the resume for the given job."""

    # Step 1 — Extract ATS keywords from job description
    keywords_response = await claude.complete(
        tailoring_prompts.KEYWORDS_PROMPT.format(description=job.description[:6000]),
        system=tailoring_prompts.KEYWORDS_SYSTEM,
        response_format="json",
    )
    keywords: list[str] = json.loads(keywords_response)
    if not isinstance(keywords, list):
        keywords = []

    # Step 2 — Rewrite resume with keywords
    resume_json = resume.model_dump_json(exclude={"raw_text"})
    tailor_response = await claude.complete(
        tailoring_prompts.TAILOR_PROMPT.format(
            title=job.title,
            org_name=job.org_name,
            keywords=", ".join(keywords),
            resume_json=resume_json,
        ),
        system=tailoring_prompts.TAILOR_SYSTEM,
        response_format="json",
        max_tokens=8192,
    )

    data = json.loads(tailor_response)
    tailored = ResumeData.model_validate(data)
    tailored.raw_text = resume.raw_text  # preserve original raw text
    return tailored
