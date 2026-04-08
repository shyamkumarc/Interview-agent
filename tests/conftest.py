"""Shared pytest fixtures."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio

from job_agent.resume.models import ContactInfo, Experience, ResumeData
from job_agent.scraper.models import JobListing, ScoredJob


@pytest.fixture
def sample_resume() -> ResumeData:
    return ResumeData(
        contact=ContactInfo(
            name="Jane Developer",
            email="jane@example.com",
            phone="+1-555-0100",
            linkedin="linkedin.com/in/janedev",
            location="San Francisco, CA",
        ),
        summary="Senior software engineer with 7 years building distributed systems in Python.",
        skills=["Python", "FastAPI", "PostgreSQL", "Redis", "Docker", "Kubernetes", "AWS"],
        experience=[
            Experience(
                company="Tech Corp",
                title="Senior Software Engineer",
                start_date="2021-01",
                end_date=None,
                bullets=[
                    "Built high-throughput data pipeline processing 10M events/day",
                    "Led migration from monolith to microservices, reducing latency by 40%",
                ],
            ),
            Experience(
                company="Startup Inc",
                title="Software Engineer",
                start_date="2018-06",
                end_date="2020-12",
                bullets=["Developed REST APIs in Python/Django serving 50K daily active users"],
            ),
        ],
        raw_text="Jane Developer\njane@example.com\nSenior Software Engineer...",
    )


@pytest.fixture
def sample_job() -> JobListing:
    return JobListing(
        org_name="Acme Corp",
        title="Senior Python Engineer",
        url="https://acme.com/jobs/senior-python-engineer",
        location="Remote",
        description=(
            "We are looking for a Senior Python Engineer to join our platform team. "
            "Requirements: 5+ years Python experience, FastAPI or Django, PostgreSQL, "
            "AWS, Docker/Kubernetes. Nice to have: Redis, distributed systems experience."
        ),
    )


@pytest.fixture
def mock_claude():
    """Mock ClaudeClient for unit tests."""
    client = AsyncMock()
    return client
