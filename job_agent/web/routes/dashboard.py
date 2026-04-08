"""Dashboard routes: application tracking and status management."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession

from job_agent.database import repository as repo
from job_agent.database.db import get_session
from job_agent.server import templates

router = APIRouter()

_STATUS_OPTIONS = [
    "shortlisted", "tailoring", "review", "approved",
    "submitted", "applied", "rejected", "interviewing",
]


@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard_page(
    request: Request,
    db: AsyncSession = Depends(get_session),
):
    """Show all tracked applications."""
    applications = await repo.get_all_applications(db)

    stats = {
        "total": len(applications),
        "applied": sum(1 for a in applications if a.status == "applied"),
        "interviewing": sum(1 for a in applications if a.status == "interviewing"),
        "rejected": sum(1 for a in applications if a.status == "rejected"),
        "pending": sum(1 for a in applications if a.status in ("shortlisted", "review", "approved", "tailoring")),
    }

    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {
            "active": "dashboard",
            "applications": applications,
            "stats": stats,
            "status_options": _STATUS_OPTIONS,
        },
    )


@router.post("/dashboard/{app_id}/status", response_class=HTMLResponse)
async def update_status(
    app_id: int,
    request: Request,
    db: AsyncSession = Depends(get_session),
):
    """HTMX endpoint: update application status inline."""
    form = await request.form()
    new_status = form.get("status", "")
    if new_status in _STATUS_OPTIONS:
        await repo.update_application_status(db, app_id, new_status)

    app = await repo.get_application(db, app_id)
    # Return updated status cell HTML
    options_html = "".join(
        f'<option value="{s}" {"selected" if app and app.status == s else ""}>{s.title()}</option>'
        for s in _STATUS_OPTIONS
    )
    return HTMLResponse(
        f'<select name="status" hx-post="/dashboard/{app_id}/status" '
        f'hx-trigger="change" hx-swap="outerHTML" '
        f'class="text-xs border border-gray-300 rounded-lg px-2 py-1 focus:ring-2 focus:ring-brand/30 outline-none">'
        f"{options_html}</select>"
    )
