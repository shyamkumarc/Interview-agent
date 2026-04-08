"""Playwright form filler — fills and submits job application forms."""

from __future__ import annotations

import asyncio
import re
from pathlib import Path
from typing import Callable, Awaitable

from job_agent.ai.form_analyst import analyze_form
from job_agent.ai.client import ClaudeClient
from job_agent.resume.models import ResumeData


async def fill_and_submit(
    page,
    resume: ResumeData,
    tailored_pdf_path: Path,
    field_mappings: list[dict],
    emit,  # Callable[[dict], Awaitable[None]] — sends WebSocket events
) -> bool:
    """
    Fill all confirmed form fields and submit.
    Returns True on success, False if submission could not be confirmed.
    """
    for mapping in field_mappings:
        selector = mapping.get("selector", "")
        value = mapping.get("value", "")
        field_type = mapping.get("field_type", "text")
        if not selector or not value:
            continue

        try:
            await emit({"type": "step", "msg": f"Filling field: {mapping.get('field_label', selector)}"})

            if value == "RESUME_PDF" or field_type == "file":
                await page.set_input_files(selector, str(tailored_pdf_path))

            elif field_type == "select":
                await page.select_option(selector, label=value)

            elif field_type == "checkbox":
                if value.lower() in ("true", "yes", "1"):
                    await page.check(selector)

            elif field_type == "textarea":
                await page.fill(selector, value)

            else:
                await page.fill(selector, value)

            await asyncio.sleep(0.2)

        except Exception as e:
            await emit({"type": "step", "msg": f"⚠ Could not fill {selector}: {e}"})

    # Click submit
    await emit({"type": "step", "msg": "Submitting form..."})
    submitted = await _click_submit(page)
    if not submitted:
        await emit({"type": "error", "msg": "Could not locate submit button."})
        return False

    # Wait for confirmation
    try:
        await page.wait_for_load_state("networkidle", timeout=15000)
        await emit({"type": "success"})
        return True
    except Exception:
        await emit({"type": "error", "msg": "Submission timed out — please verify manually."})
        return False


async def _click_submit(page) -> bool:
    """Try common submit button selectors."""
    selectors = [
        "button[type='submit']",
        "input[type='submit']",
        "button:has-text('Submit')",
        "button:has-text('Apply')",
        "button:has-text('Send Application')",
        "[data-automation-id='click_apply']",
    ]
    for sel in selectors:
        try:
            btn = await page.query_selector(sel)
            if btn:
                await btn.click()
                return True
        except Exception:
            continue
    return False
