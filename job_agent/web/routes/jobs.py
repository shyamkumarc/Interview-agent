"""Jobs routes: display scored jobs, handle selection."""

from __future__ import annotations

import json

from fastapi import APIRouter, Cookie, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from job_agent.database import repository as repo
from job_agent.database.db import get_session
from job_agent.scraper.models import ScoredJob, JobListing
from job_agent.server import templates

router = APIRouter()


@router.get("/jobs/{task_id}", response_class=HTMLResponse)
async def jobs_page(
    task_id: str,
    request: Request,
    db: AsyncSession = Depends(get_session),
    session_id: str | None = Cookie(default=None),
):
    """Display matched and scored jobs for selection."""
    applications = await repo.get_applications_for_task(db, task_id)

    # Rebuild ScoredJob objects from DB for template rendering
    scored_jobs = []
    for app in applications:
        reasoning_data = json.loads(app.reasoning_json or "{}")
        job = JobListing(
            id=app.job_id,
            org_name=app.org_name,
            title=app.job_title,
            url=app.job_url,
            description="",
        )
        scored_jobs.append({
            "job": job,
            "app_id": app.id,
            "score": app.match_score,
            "reasoning": reasoning_data.get("reasoning", ""),
            "matching_skills": reasoning_data.get("matching_skills", []),
            "gaps": reasoning_data.get("gaps", []),
        })

    return templates.TemplateResponse(
        request,
        "jobs.html",
        {
            "task_id": task_id,
            "session_id": session_id or "",
            "jobs": scored_jobs,
        },
    )


@router.post("/jobs/{task_id}/select")
async def select_jobs(
    task_id: str,
    request: Request,
    db: AsyncSession = Depends(get_session),
    session_id: str | None = Cookie(default=None),
):
    """User has selected jobs; start tailoring and redirect to first review page."""
    form = await request.form()
    selected_job_ids = form.getlist("job_ids")

    if not selected_job_ids:
        return RedirectResponse(f"/jobs/{task_id}", status_code=303)

    # Get session for resume data
    sid = int(session_id) if session_id else None
    if not sid:
        return RedirectResponse("/", status_code=303)

    db_session = await repo.get_session_by_id(db, sid)
    if not db_session or not db_session.resume_data_json:
        return RedirectResponse("/", status_code=303)

    from job_agent.resume.models import ResumeData
    resume = ResumeData.model_validate_json(db_session.resume_data_json)

    # Mark selected applications for tailoring and trigger background tailoring
    import asyncio
    from job_agent.ai.client import ClaudeClient
    from job_agent.ai.resume_tailor import tailor_resume
    from job_agent.resume.generator import generate_pdf
    from pathlib import Path

    claude = ClaudeClient()
    selected_app_ids = []

    for job_id in selected_job_ids:
        app = None
        applications = await repo.get_applications_for_task(db, task_id)
        for a in applications:
            if a.job_id == job_id:
                app = a
                break
        if app:
            selected_app_ids.append(app.id)
            await repo.update_application_status(db, app.id, "tailoring")

    if not selected_app_ids:
        return RedirectResponse(f"/jobs/{task_id}", status_code=303)

    # Launch tailoring in background
    async def _tailor_all():
        for app_id in selected_app_ids:
            async with (await _get_db_session()) as db2:
                app = await repo.get_application(db2, app_id)
                if not app:
                    continue
                try:
                    from job_agent.scraper.models import JobListing
                    from datetime import datetime
                    job = JobListing(
                        id=app.job_id,
                        org_name=app.org_name,
                        title=app.job_title,
                        url=app.job_url,
                        description="",
                        scraped_at=datetime.utcnow(),
                    )
                    tailored = await tailor_resume(resume, job, claude)
                    output_path = Path("output/tailored") / f"resume_{app_id}.pdf"
                    generate_pdf(tailored, output_path)
                    app.tailored_resume_path = str(output_path)
                    app.status = "review"

                    # Analyze form fields
                    from job_agent.scraper.browser import new_page
                    from job_agent.ai.form_analyst import analyze_form
                    try:
                        page = await new_page()
                        await page.goto(app.job_url, wait_until="networkidle", timeout=20000)
                        mappings = await analyze_form(page, tailored, claude)
                        await page.context.close()
                        app.field_mappings_json = json.dumps(mappings)
                    except Exception:
                        app.field_mappings_json = "[]"

                    await db2.commit()
                except Exception as e:
                    await repo.update_application_status(db2, app_id, "review")

    async def _get_db_session():
        from job_agent.database.db import get_session_factory
        return get_session_factory()()

    asyncio.create_task(_tailor_all())

    # Redirect to first review page
    first_id = selected_app_ids[0]
    return RedirectResponse(f"/apply/{first_id}/review", status_code=303)
