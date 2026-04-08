"""Apply routes: review tailored resume + form fields, submit application."""

from __future__ import annotations

import asyncio
import json
import uuid
from pathlib import Path

from fastapi import APIRouter, Cookie, Depends, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from job_agent.database import repository as repo
from job_agent.database.db import get_session
from job_agent.server import templates
from job_agent.utils.task_manager import task_manager

router = APIRouter()


@router.get("/apply/{app_id}/review", response_class=HTMLResponse)
async def review_page(
    app_id: int,
    request: Request,
    db: AsyncSession = Depends(get_session),
    session_id: str | None = Cookie(default=None),
):
    """Show tailored resume preview and field mappings for approval."""
    app = await repo.get_application(db, app_id)
    if not app:
        return RedirectResponse("/dashboard", status_code=303)

    # Wait a moment if still tailoring
    attempts = 0
    while app.status == "tailoring" and attempts < 30:
        await asyncio.sleep(2)
        await db.refresh(app)
        attempts += 1

    field_mappings = json.loads(app.field_mappings_json or "[]")
    resume_filename = Path(app.tailored_resume_path).name if app.tailored_resume_path else ""

    return templates.TemplateResponse(
        request,
        "apply_review.html",
        {
            "app": app,
            "field_mappings": field_mappings,
            "resume_filename": resume_filename,
            "current": 1,
            "total": 1,
            "next_app_id": None,
        },
    )


@router.post("/apply/{app_id}/confirm")
async def confirm_application(
    app_id: int,
    request: Request,
    db: AsyncSession = Depends(get_session),
    session_id: str | None = Cookie(default=None),
):
    """Save confirmed field mappings and start submission."""
    form = await request.form()
    selectors = form.getlist("selector[]")
    field_types = form.getlist("field_type[]")
    values = form.getlist("value[]")

    confirmed_mappings = [
        {"selector": s, "field_type": ft, "value": v, "confidence": 1.0}
        for s, ft, v in zip(selectors, field_types, values)
    ]

    app = await repo.get_application(db, app_id)
    if not app:
        return RedirectResponse("/dashboard", status_code=303)

    # Save confirmed mappings
    app.field_mappings_json = json.dumps(confirmed_mappings)
    app.status = "approved"
    await db.commit()

    # Create submission task
    submit_task_id = f"submit_{app_id}_{uuid.uuid4().hex[:8]}"
    task_manager.create(submit_task_id)

    # Build job and org info
    tailored_pdf_path = Path(app.tailored_resume_path) if app.tailored_resume_path else None

    # Get org credentials
    sid = int(session_id) if session_id else None
    org_credentials: dict = {}
    if sid:
        org_rows = await repo.get_orgs_for_session(db, sid)
        for org_row in org_rows:
            if org_row.name == app.org_name:
                org_credentials = repo.org_to_dict(org_row)
                break

    # Rebuild job listing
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

    # Get resume data
    db_session = await repo.get_session_by_id(db, sid) if sid else None
    from job_agent.resume.models import ResumeData
    resume = ResumeData(contact=__import__("job_agent.resume.models", fromlist=["ContactInfo"]).ContactInfo(
        name="", email=""
    ))
    if db_session and db_session.resume_data_json:
        resume = ResumeData.model_validate_json(db_session.resume_data_json)

    # Launch submission in background
    from job_agent.applicator.submission import run_submission
    asyncio.create_task(
        run_submission(
            app_id=app_id,
            job=job,
            resume=resume,
            org_credentials=org_credentials,
            confirmed_mappings=confirmed_mappings,
            tailored_pdf_path=tailored_pdf_path,
            submit_task_id=submit_task_id,
        )
    )

    return RedirectResponse(
        f"/apply/{app_id}/submit?submit_task_id={submit_task_id}",
        status_code=303,
    )


@router.get("/apply/{app_id}/submit", response_class=HTMLResponse)
async def submit_page(
    app_id: int,
    request: Request,
    submit_task_id: str = "",
    db: AsyncSession = Depends(get_session),
):
    """Show real-time submission progress."""
    app = await repo.get_application(db, app_id)
    if not app:
        return RedirectResponse("/dashboard", status_code=303)

    return templates.TemplateResponse(
        request,
        "apply_submit.html",
        {
            "app_id": app_id,
            "submit_task_id": submit_task_id,
            "job_title": app.job_title,
            "org_name": app.org_name,
            "next_url": "/dashboard",
            "is_last": True,
        },
    )


@router.websocket("/apply/{app_id}/submit/ws")
async def submit_ws(
    app_id: int,
    websocket: WebSocket,
    submit_task_id: str = "",
):
    """WebSocket for streaming submission progress."""
    await websocket.accept()

    task_key = submit_task_id or f"submit_{app_id}"
    queue = task_manager.subscribe(task_key)

    try:
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=120.0)
                await websocket.send_json(event)
                if event.get("type") in ("success", "error"):
                    break
            except asyncio.TimeoutError:
                await websocket.send_json({"type": "error", "msg": "Submission timed out."})
                break
    except WebSocketDisconnect:
        pass
    finally:
        task_manager.unsubscribe(task_key, queue)
