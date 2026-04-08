"""CRUD operations for all ORM models."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from job_agent.database.models import Application, OrgConfig, ScrapingCache, ScanTask, UserSession
from job_agent.utils.security import encrypt, decrypt


# ── UserSession ──────────────────────────────────────────────────────────────

async def create_session(db: AsyncSession) -> UserSession:
    session = UserSession()
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return session


async def get_session_by_id(db: AsyncSession, session_id: int) -> UserSession | None:
    result = await db.execute(select(UserSession).where(UserSession.id == session_id))
    return result.scalar_one_or_none()


async def update_session_resume(db: AsyncSession, session_id: int, resume_path: str, resume_data_json: str) -> None:
    session = await get_session_by_id(db, session_id)
    if session:
        session.resume_path = resume_path
        session.resume_data_json = resume_data_json
        await db.commit()


# ── OrgConfig ─────────────────────────────────────────────────────────────────

async def save_orgs(db: AsyncSession, session_id: int, orgs: list[dict]) -> list[OrgConfig]:
    # Delete existing orgs for this session
    existing = await db.execute(select(OrgConfig).where(OrgConfig.session_id == session_id))
    for org in existing.scalars().all():
        await db.delete(org)

    saved = []
    for o in orgs:
        org = OrgConfig(
            session_id=session_id,
            name=o["name"],
            career_url=o["career_url"],
            ats_hint=o.get("ats_hint", "auto"),
            username=o.get("username", ""),
            password_encrypted=encrypt(o.get("password", "")),
            filters_json=json.dumps(o.get("filters", {})),
        )
        db.add(org)
        saved.append(org)

    await db.commit()
    return saved


async def get_orgs_for_session(db: AsyncSession, session_id: int) -> list[OrgConfig]:
    result = await db.execute(select(OrgConfig).where(OrgConfig.session_id == session_id))
    return list(result.scalars().all())


def org_to_dict(org: OrgConfig) -> dict:
    """Return org data with decrypted password (for use in scraper, never sent to browser)."""
    return {
        "name": org.name,
        "career_url": org.career_url,
        "ats_hint": org.ats_hint,
        "username": org.username,
        "password": decrypt(org.password_encrypted),
        "filters": json.loads(org.filters_json or "{}"),
    }


# ── ScanTask ──────────────────────────────────────────────────────────────────

async def create_scan_task(db: AsyncSession, task_id: str, session_id: int) -> ScanTask:
    task = ScanTask(id=task_id, session_id=session_id, status="pending")
    db.add(task)
    await db.commit()
    await db.refresh(task)
    return task


async def update_scan_task_status(db: AsyncSession, task_id: str, status: str) -> None:
    result = await db.execute(select(ScanTask).where(ScanTask.id == task_id))
    task = result.scalar_one_or_none()
    if task:
        task.status = status
        if status == "running":
            task.started_at = datetime.now(timezone.utc)
        elif status in ("complete", "error"):
            task.completed_at = datetime.now(timezone.utc)
        await db.commit()


# ── Application ───────────────────────────────────────────────────────────────

async def upsert_application(db: AsyncSession, data: dict) -> Application:
    result = await db.execute(select(Application).where(Application.job_id == data["job_id"]))
    app = result.scalar_one_or_none()
    if app is None:
        app = Application(job_id=data["job_id"])
        db.add(app)

    for key, val in data.items():
        if hasattr(app, key):
            setattr(app, key, val)

    await db.commit()
    await db.refresh(app)
    return app


async def get_application(db: AsyncSession, app_id: int) -> Application | None:
    result = await db.execute(select(Application).where(Application.id == app_id))
    return result.scalar_one_or_none()


async def get_applications_for_task(db: AsyncSession, task_id: str) -> list[Application]:
    result = await db.execute(
        select(Application)
        .where(Application.scan_task_id == task_id)
        .order_by(Application.match_score.desc())
    )
    return list(result.scalars().all())


async def get_all_applications(db: AsyncSession) -> list[Application]:
    result = await db.execute(
        select(Application).order_by(Application.created_at.desc())
    )
    return list(result.scalars().all())


async def update_application_status(db: AsyncSession, app_id: int, status: str) -> None:
    app = await get_application(db, app_id)
    if app:
        app.status = status
        if status == "applied":
            app.applied_at = datetime.now(timezone.utc)
        await db.commit()


# ── ScrapingCache ─────────────────────────────────────────────────────────────

async def get_cached_jobs(db: AsyncSession, org_name: str) -> list[dict]:
    now = datetime.now(timezone.utc)
    result = await db.execute(
        select(ScrapingCache)
        .where(ScrapingCache.org_name == org_name)
        .where(ScrapingCache.expires_at > now)
    )
    return [json.loads(row.job_json) for row in result.scalars().all()]


async def cache_job(db: AsyncSession, org_name: str, job_id: str, job_json: str) -> None:
    now = datetime.now(timezone.utc)
    result = await db.execute(select(ScrapingCache).where(ScrapingCache.job_id == job_id))
    cached = result.scalar_one_or_none()
    if cached is None:
        cached = ScrapingCache(job_id=job_id, org_name=org_name)
        db.add(cached)
    cached.job_json = job_json
    cached.cached_at = now
    cached.expires_at = now + timedelta(hours=24)
    await db.commit()
