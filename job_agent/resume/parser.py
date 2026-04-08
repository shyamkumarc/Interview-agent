"""PDF resume parser: PyMuPDF extracts text, Claude structures it."""

from __future__ import annotations

import json
from pathlib import Path

import fitz  # PyMuPDF

from job_agent.resume.models import ResumeData


def extract_text(pdf_path: Path) -> str:
    """Extract plain text from a PDF preserving rough layout."""
    doc = fitz.open(str(pdf_path))
    pages = []
    for page in doc:
        pages.append(page.get_text("text"))
    doc.close()
    return "\n\n".join(pages)


async def parse_resume(pdf_path: Path, claude_client) -> ResumeData:
    """Extract structured ResumeData from a PDF using Claude."""
    raw_text = extract_text(pdf_path)

    schema = ResumeData.model_json_schema()
    system = (
        "You are a resume parser. Extract structured information from the resume text provided. "
        "Return ONLY valid JSON matching the schema exactly. "
        "Do not infer, fabricate, or add any information not present in the text. "
        "For bullet points, preserve the original wording. "
        "For dates use format YYYY-MM where possible, or the original text if unclear."
    )
    prompt = f"""Extract structured data from this resume.

Schema:
{json.dumps(schema, indent=2)}

Resume text:
{raw_text}

Return only the JSON object, no other text."""

    response = await claude_client.complete(prompt, system=system, response_format="json")
    data = json.loads(response)
    resume = ResumeData.model_validate(data)
    resume.raw_text = raw_text
    return resume
