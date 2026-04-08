"""Form field analysis — maps application form fields to resume data via Claude."""

from __future__ import annotations

import json

from job_agent.ai.client import ClaudeClient
from job_agent.ai.prompts import form_analysis as form_prompts
from job_agent.resume.models import ResumeData


async def analyze_form(
    page,  # Playwright Page
    resume: ResumeData,
    claude: ClaudeClient,
) -> list[dict]:
    """
    Inspect the application form on the current page and return a list of
    field mappings: [{selector, field_label, value, field_type, confidence, note}].
    """
    # Collect all form fields from page
    fields = await page.evaluate("""
        () => Array.from(
            document.querySelectorAll('input, textarea, select')
        ).map(el => ({
            selector: el.id ? `#${el.id}` : (el.name ? `[name="${el.name}"]` : el.tagName.toLowerCase()),
            label: (document.querySelector(`label[for="${el.id}"]`) || {}).innerText || el.placeholder || el.name || el.id || '',
            type: el.type || el.tagName.toLowerCase(),
            required: el.required,
            options: el.tagName === 'SELECT' ? Array.from(el.options).map(o => o.text) : []
        })).filter(f => f.type !== 'hidden' && f.type !== 'submit' && f.type !== 'button')
    """)

    if not fields:
        return []

    # Derive years of experience from most recent role
    years_exp = "N/A"
    current_title = ""
    current_company = ""
    if resume.experience:
        current_title = resume.experience[0].title
        current_company = resume.experience[0].company

    prompt = form_prompts.PROMPT_TEMPLATE.format(
        fields_json=json.dumps(fields[:40], indent=2),
        name=resume.contact.name,
        email=resume.contact.email,
        phone=resume.contact.phone or "",
        location=resume.contact.location or "",
        linkedin=resume.contact.linkedin or "",
        github=resume.contact.github or "",
        current_title=current_title,
        current_company=current_company,
        years_exp=years_exp,
        skills=", ".join(resume.skills[:15]),
    )

    response = await claude.complete(
        prompt,
        system=form_prompts.SYSTEM,
        response_format="json",
        model="claude-haiku-4-5-20251001",
    )

    mappings = json.loads(response)
    return mappings if isinstance(mappings, list) else []
