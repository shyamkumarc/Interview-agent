"""Submission orchestrator — drives the full apply flow for one job."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from job_agent.ai.client import ClaudeClient
from job_agent.ai.form_analyst import analyze_form
from job_agent.ai.resume_tailor import tailor_resume
from job_agent.applicator.form_filler import fill_and_submit
from job_agent.database import repository as repo
from job_agent.database.db import get_session_factory
from job_agent.resume.generator import generate_pdf
from job_agent.resume.models import ResumeData
from job_agent.scraper.browser import new_page
from job_agent.scraper.models import JobListing
from job_agent.utils.task_manager import task_manager


async def run_submission(
    app_id: int,
    job: JobListing,
    resume: ResumeData,
    org_credentials: dict,
    confirmed_mappings: list[dict],
    tailored_pdf_path: Path,
    submit_task_id: str,
) -> None:
    """
    Background task: open the job application page, fill the form, and submit.
    Streams progress via task_manager events.
    """

    async def emit(event: dict) -> None:
        await task_manager.emit(submit_task_id, event)

    db_factory = get_session_factory()

    async with db_factory() as db:
        await repo.update_application_status(db, app_id, "submitted")

    page = await new_page()

    try:
        await emit({"type": "step", "msg": f"Opening application page for {job.title}..."})

        # Log in if credentials provided
        if org_credentials.get("username") and org_credentials.get("password"):
            await emit({"type": "step", "msg": "Logging in..."})
            # Navigate to job URL — for most ATS systems this triggers a sign-in redirect
            await page.goto(job.url, wait_until="networkidle", timeout=30000)

            # Try to fill login form if present
            try:
                email_input = await page.query_selector("input[type='email'], input[name*='email'], input[name*='username']")
                if email_input:
                    await email_input.fill(org_credentials["username"])
                    pw_input = await page.query_selector("input[type='password']")
                    if pw_input:
                        await pw_input.fill(org_credentials["password"])
                        submit = await page.query_selector("button[type='submit'], input[type='submit']")
                        if submit:
                            await submit.click()
                            await page.wait_for_load_state("networkidle")
            except Exception:
                pass
        else:
            await page.goto(job.url, wait_until="networkidle", timeout=30000)

        await emit({"type": "step", "msg": "Filling application form..."})
        success = await fill_and_submit(page, resume, tailored_pdf_path, confirmed_mappings, emit)

        async with db_factory() as db:
            status = "applied" if success else "review"
            await repo.update_application_status(db, app_id, status)

    except Exception as e:
        await emit({"type": "error", "msg": str(e)})
        async with db_factory() as db:
            await repo.update_application_status(db, app_id, "review")
    finally:
        try:
            await page.context.close()
        except Exception:
            pass
