"""Setup routes: resume upload, org management, session creation."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Cookie, Depends, File, Request, UploadFile
from fastapi.responses import HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession

from job_agent.ai.client import ClaudeClient
from job_agent.config.models import AppSettings
from job_agent.database import repository as repo
from job_agent.database.db import get_session
from job_agent.resume.parser import parse_resume
from job_agent.server import templates

router = APIRouter()
UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

_claude = ClaudeClient()


@router.get("/", response_class=HTMLResponse)
async def setup_page(
    request: Request,
    db: AsyncSession = Depends(get_session),
    session_id: str | None = Cookie(default=None),
):
    orgs: list[dict] = []
    settings = AppSettings()
    resume_preview = None

    if session_id:
        try:
            sid = int(session_id)
            db_session = await repo.get_session_by_id(db, sid)
            if db_session:
                org_rows = await repo.get_orgs_for_session(db, sid)
                orgs = [repo.org_to_dict(o) for o in org_rows]
                if db_session.resume_data_json:
                    rd = json.loads(db_session.resume_data_json)
                    resume_preview = {
                        "name": rd.get("contact", {}).get("name", ""),
                        "email": rd.get("contact", {}).get("email", ""),
                        "skills": rd.get("skills", []),
                        "exp_count": len(rd.get("experience", [])),
                    }
        except Exception:
            session_id = None

    return templates.TemplateResponse(
        request,
        "setup.html",
        {
            "active": "setup",
            "session_id": session_id or "",
            "orgs": orgs,
            "settings": settings.model_dump(),
            "resume_preview": resume_preview,
        },
    )


@router.post("/resume/upload", response_class=HTMLResponse)
async def upload_resume(
    request: Request,
    resume: UploadFile = File(...),
    db: AsyncSession = Depends(get_session),
    session_id: str | None = Cookie(default=None),
):
    sid = int(session_id) if session_id else None
    if sid is None:
        db_sess = await repo.create_session(db)
        sid = db_sess.id

    filename = f"resume_{sid}.pdf"
    pdf_path = UPLOAD_DIR / filename
    content = await resume.read()
    pdf_path.write_bytes(content)

    try:
        resume_data = await parse_resume(pdf_path, _claude)
        preview_skills = ", ".join(resume_data.skills[:8])
        exp_count = len(resume_data.experience)
        await repo.update_session_resume(db, sid, str(pdf_path), resume_data.model_dump_json())
        status_html = (
            '<div id="resume-preview" class="mt-4 p-4 bg-gray-50 rounded-xl border border-gray-200 text-sm">'
            '<p class="font-semibold text-gray-700 mb-2">&#10003; Resume parsed successfully</p>'
            f'<p><span class="text-gray-500">Name:</span> {resume_data.contact.name}</p>'
            f'<p><span class="text-gray-500">Email:</span> {resume_data.contact.email}</p>'
            f'<p><span class="text-gray-500">Skills:</span> {preview_skills}</p>'
            f'<p><span class="text-gray-500">Experience:</span> {exp_count} role(s)</p>'
            "</div>"
        )
    except Exception as e:
        status_html = (
            '<div id="resume-preview" class="mt-4 p-4 bg-red-50 rounded-xl border border-red-200 text-sm text-red-700">'
            f"&#10007; Failed to parse resume: {str(e)[:200]}"
            "</div>"
        )

    response = HTMLResponse(content=status_html)
    response.set_cookie("session_id", str(sid), httponly=True, samesite="lax")
    return response


@router.post("/orgs/add-row", response_class=HTMLResponse)
async def add_org_row(request: Request):
    """Return a blank org row HTML partial (appended by HTMX)."""
    form = await request.form()
    existing_names = form.getlist("org_name[]")
    index = len(existing_names)
    # Build org row HTML inline (avoids async body rendering complexity)
    html = _org_row_html(index, {})
    return HTMLResponse(content=html)


def _org_row_html(index: int, org: dict) -> str:
    name = org.get("name", "")
    career_url = org.get("career_url", "")
    ats_hint = org.get("ats_hint", "auto")
    username = org.get("username", "")

    def _selected(val: str) -> str:
        return "selected" if ats_hint == val else ""

    return f"""
<div class="org-row border border-gray-200 rounded-xl p-4 bg-gray-50 space-y-3" data-index="{index}">
  <div class="flex items-start gap-2">
    <div class="flex-1 grid grid-cols-2 gap-3">
      <div>
        <label class="text-xs text-gray-500 font-medium">Organisation Name</label>
        <input type="text" name="org_name[]" value="{name}" placeholder="e.g. Stripe"
          class="w-full mt-1 px-3 py-2 text-sm border border-gray-300 rounded-lg focus:ring-2 focus:ring-brand/30 focus:border-brand outline-none" required>
      </div>
      <div>
        <label class="text-xs text-gray-500 font-medium">ATS System</label>
        <select name="ats_hint[]"
          class="w-full mt-1 px-3 py-2 text-sm border border-gray-300 rounded-lg focus:ring-2 focus:ring-brand/30 focus:border-brand outline-none bg-white">
          <option value="auto" {_selected("auto")}>Auto-detect</option>
          <option value="greenhouse" {_selected("greenhouse")}>Greenhouse</option>
          <option value="lever" {_selected("lever")}>Lever</option>
          <option value="workday" {_selected("workday")}>Workday</option>
          <option value="generic" {_selected("generic")}>Generic</option>
        </select>
      </div>
    </div>
    <button type="button" onclick="this.closest('.org-row').remove()"
      class="mt-5 text-gray-400 hover:text-red-500 transition-colors">
      <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/>
      </svg>
    </button>
  </div>
  <div>
    <label class="text-xs text-gray-500 font-medium">Career Page URL</label>
    <input type="url" name="career_url[]" value="{career_url}"
      placeholder="https://boards.greenhouse.io/yourcompany"
      class="w-full mt-1 px-3 py-2 text-sm border border-gray-300 rounded-lg focus:ring-2 focus:ring-brand/30 focus:border-brand outline-none" required>
  </div>
  <details class="group">
    <summary class="text-xs text-gray-500 font-medium cursor-pointer flex items-center gap-1 hover:text-brand">
      &#9658; Login credentials (optional)
    </summary>
    <div class="mt-2 grid grid-cols-2 gap-3">
      <div>
        <label class="text-xs text-gray-500">Email / Username</label>
        <input type="text" name="username[]" value="{username}" autocomplete="off"
          class="w-full mt-1 px-3 py-2 text-sm border border-gray-300 rounded-lg focus:ring-2 focus:ring-brand/30 focus:border-brand outline-none">
      </div>
      <div>
        <label class="text-xs text-gray-500">Password</label>
        <input type="password" name="password[]" autocomplete="new-password"
          class="w-full mt-1 px-3 py-2 text-sm border border-gray-300 rounded-lg focus:ring-2 focus:ring-brand/30 focus:border-brand outline-none">
      </div>
    </div>
  </details>
  <details class="group">
    <summary class="text-xs text-gray-500 font-medium cursor-pointer flex items-center gap-1 hover:text-brand">
      &#9658; Keyword filters (optional)
    </summary>
    <div class="mt-2 space-y-2">
      <div>
        <label class="text-xs text-gray-500">Include keywords (comma-separated)</label>
        <input type="text" name="filter_keywords[]" placeholder="python, backend, remote"
          class="w-full mt-1 px-3 py-2 text-sm border border-gray-300 rounded-lg focus:ring-2 focus:ring-brand/30 focus:border-brand outline-none">
      </div>
      <div>
        <label class="text-xs text-gray-500">Exclude keywords</label>
        <input type="text" name="filter_exclude[]" placeholder="manager, director"
          class="w-full mt-1 px-3 py-2 text-sm border border-gray-300 rounded-lg focus:ring-2 focus:ring-brand/30 focus:border-brand outline-none">
      </div>
    </div>
  </details>
</div>"""
