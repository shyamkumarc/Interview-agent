"""Scan routes: start scan task, WebSocket streaming progress."""

from __future__ import annotations

import asyncio
import json
import uuid
from pathlib import Path

from fastapi import APIRouter, Cookie, Depends, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from job_agent.ai.client import ClaudeClient
from job_agent.ai.scorer import score_batch
from job_agent.config.models import AppSettings
from job_agent.database import repository as repo
from job_agent.database.db import get_session, get_session_factory
from job_agent.resume.models import ResumeData
from job_agent.scraper.extractors.generic import GenericExtractor
from job_agent.scraper.extractors.greenhouse import GreenhouseExtractor
from job_agent.scraper.extractors.lever import LeverExtractor
from job_agent.scraper.extractors.workday import WorkdayExtractor
from job_agent.scraper.browser import new_page
from job_agent.scraper.navigator import detect_ats
from job_agent.server import templates
from job_agent.utils.task_manager import task_manager

router = APIRouter()
_claude = ClaudeClient()


@router.post("/scan/start")
async def start_scan(
    request: Request,
    db: AsyncSession = Depends(get_session),
    session_id: str | None = Cookie(default=None),
):
    """Parse form, save orgs, create scan task, kick off background scan."""
    form = await request.form()

    # Parse settings
    match_threshold = int(form.get("match_threshold", 60))
    max_jobs_per_org = int(form.get("max_jobs_per_org", 50))

    # Ensure session
    sid = int(session_id) if session_id else None
    if sid is None:
        db_sess = await repo.create_session(db)
        sid = db_sess.id

    db_session = await repo.get_session_by_id(db, sid)
    if not db_session or not db_session.resume_data_json:
        return RedirectResponse("/", status_code=303)

    # Parse orgs from form
    org_names = form.getlist("org_name[]")
    career_urls = form.getlist("career_url[]")
    ats_hints = form.getlist("ats_hint[]")
    usernames = form.getlist("username[]")
    passwords = form.getlist("password[]")
    filter_keywords = form.getlist("filter_keywords[]")
    filter_excludes = form.getlist("filter_exclude[]")

    orgs = []
    for i, (name, url) in enumerate(zip(org_names, career_urls)):
        if not name.strip() or not url.strip():
            continue
        kw_raw = filter_keywords[i] if i < len(filter_keywords) else ""
        ex_raw = filter_excludes[i] if i < len(filter_excludes) else ""
        orgs.append({
            "name": name.strip(),
            "career_url": url.strip(),
            "ats_hint": ats_hints[i] if i < len(ats_hints) else "auto",
            "username": usernames[i] if i < len(usernames) else "",
            "password": passwords[i] if i < len(passwords) else "",
            "filters": {
                "keywords": [k.strip() for k in kw_raw.split(",") if k.strip()],
                "exclude_keywords": [k.strip() for k in ex_raw.split(",") if k.strip()],
            },
        })

    if not orgs:
        return RedirectResponse("/", status_code=303)

    await repo.save_orgs(db, sid, orgs)

    # Create scan task
    task_id = str(uuid.uuid4())
    await repo.create_scan_task(db, task_id, sid)
    task_manager.create(task_id)

    # Launch background scan
    resume_data = ResumeData.model_validate_json(db_session.resume_data_json)
    settings = AppSettings(match_threshold=match_threshold, max_jobs_per_org=max_jobs_per_org)
    asyncio.create_task(
        _run_scan(task_id, sid, orgs, resume_data, settings)
    )

    response = RedirectResponse(f"/scan/{task_id}", status_code=303)
    response.set_cookie("session_id", str(sid), httponly=True, samesite="lax")
    return response


async def _run_scan(
    task_id: str,
    session_id: int,
    orgs: list[dict],
    resume: ResumeData,
    settings: AppSettings,
) -> None:
    """Background task: scrape all orgs, score jobs, persist results."""
    db_factory = get_session_factory()

    async with db_factory() as db:
        await repo.update_scan_task_status(db, task_id, "running")

    total_matched = 0

    for org in orgs:
        await task_manager.emit(task_id, {"type": "org_start", "org": org["name"]})

        try:
            ats = detect_ats(org["career_url"], org.get("ats_hint", "auto"))
            jobs = []

            if ats == "greenhouse":
                extractor = GreenhouseExtractor()
                jobs = await extractor.extract_listings(org, max_jobs=settings.max_jobs_per_org)
            elif ats == "lever":
                extractor = LeverExtractor()
                jobs = await extractor.extract_listings(org, max_jobs=settings.max_jobs_per_org)
            elif ats == "workday":
                page = await new_page()
                try:
                    extractor = WorkdayExtractor(page)
                    jobs = await extractor.extract_listings(org, max_jobs=settings.max_jobs_per_org)
                finally:
                    await page.context.close()
            else:
                page = await new_page()
                try:
                    extractor = GenericExtractor(page, _claude)
                    jobs = await extractor.extract_listings(org, max_jobs=settings.max_jobs_per_org)
                finally:
                    await page.context.close()

            # Apply keyword filters
            kw_filter = [k.lower() for k in org.get("filters", {}).get("keywords", [])]
            ex_filter = [k.lower() for k in org.get("filters", {}).get("exclude_keywords", [])]
            if kw_filter:
                jobs = [j for j in jobs if any(k in j.title.lower() or k in j.description.lower() for k in kw_filter)]
            if ex_filter:
                jobs = [j for j in jobs if not any(k in j.title.lower() for k in ex_filter)]

            await task_manager.emit(task_id, {"type": "jobs_found", "org": org["name"], "count": len(jobs)})

            if not jobs:
                await task_manager.emit(task_id, {"type": "org_done", "org": org["name"], "matched": 0})
                continue

            scored_count = 0

            async def _progress(current: int, total: int, scored) -> None:
                await task_manager.emit(task_id, {
                    "type": "scoring",
                    "org": org["name"],
                    "current": current,
                    "total": total,
                })

            scored_jobs = await score_batch(
                jobs,
                resume,
                _claude,
                threshold=settings.match_threshold,
                progress_callback=_progress,
            )

            # Persist matched jobs
            async with db_factory() as db:
                for scored in scored_jobs:
                    reasoning_data = {
                        "reasoning": scored.reasoning,
                        "matching_skills": scored.matching_skills,
                        "gaps": scored.gaps,
                    }
                    await repo.upsert_application(db, {
                        "scan_task_id": task_id,
                        "job_id": scored.job.id,
                        "org_name": scored.job.org_name,
                        "job_title": scored.job.title,
                        "job_url": scored.job.url,
                        "match_score": scored.score,
                        "reasoning_json": json.dumps(reasoning_data),
                        "status": "shortlisted",
                    })

            total_matched += len(scored_jobs)
            await task_manager.emit(task_id, {
                "type": "org_done",
                "org": org["name"],
                "matched": len(scored_jobs),
            })

        except Exception as e:
            await task_manager.emit(task_id, {"type": "error", "msg": f"{org['name']}: {e}"})

    await task_manager.emit(task_id, {"type": "scan_complete", "total_matched": total_matched})
    async with db_factory() as db:
        await repo.update_scan_task_status(db, task_id, "complete")


@router.get("/scan/{task_id}", response_class=HTMLResponse)
async def scan_progress_page(
    task_id: str,
    request: Request,
    db: AsyncSession = Depends(get_session),
    session_id: str | None = Cookie(default=None),
):
    """Render the scan progress page."""
    task = await db.get(
        __import__("job_agent.database.models", fromlist=["ScanTask"]).ScanTask,
        task_id,
    )
    orgs: list[str] = []
    if task and session_id:
        try:
            org_rows = await repo.get_orgs_for_session(db, int(session_id))
            orgs = [o.name for o in org_rows]
        except Exception:
            pass

    return templates.TemplateResponse(
        request,
        "scan_progress.html",
        {"task_id": task_id, "orgs": orgs},
    )


@router.websocket("/scan/{task_id}/ws")
async def scan_ws(task_id: str, websocket: WebSocket):
    """WebSocket endpoint for streaming scan progress to the browser."""
    await websocket.accept()
    queue = task_manager.subscribe(task_id)

    # If scan is already complete, emit a synthetic complete event
    entry = task_manager.get(task_id)

    try:
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=60.0)
                await websocket.send_json(event)
                if event.get("type") == "scan_complete":
                    break
            except asyncio.TimeoutError:
                await websocket.send_json({"type": "ping"})
    except WebSocketDisconnect:
        pass
    finally:
        task_manager.unsubscribe(task_id, queue)
