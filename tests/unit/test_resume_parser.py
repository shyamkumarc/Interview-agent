"""Unit tests for resume parser."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from job_agent.resume.models import ResumeData


@pytest.mark.asyncio
async def test_parse_resume_returns_resume_data(mock_claude, tmp_path):
    """parse_resume should return a valid ResumeData from Claude's JSON response."""
    # Arrange: create a minimal PDF stub (not a real PDF — we mock PyMuPDF)
    pdf_path = tmp_path / "test_resume.pdf"
    pdf_path.write_bytes(b"%PDF-1.4 fake")

    mock_response = json.dumps({
        "contact": {"name": "John Doe", "email": "john@example.com"},
        "summary": "Software engineer with 5 years experience",
        "skills": ["Python", "FastAPI", "Docker"],
        "experience": [
            {
                "company": "Acme",
                "title": "Engineer",
                "start_date": "2020-01",
                "end_date": None,
                "bullets": ["Built APIs", "Led migrations"],
            }
        ],
        "education": [{"institution": "MIT", "degree": "BS Computer Science"}],
        "projects": [],
        "certifications": [],
        "raw_text": "",
    })
    mock_claude.complete = AsyncMock(return_value=mock_response)

    with patch("job_agent.resume.parser.fitz") as mock_fitz:
        mock_doc = MagicMock()
        mock_page = MagicMock()
        mock_page.get_text.return_value = "John Doe\nSoftware Engineer\nAcme Corp"
        mock_doc.__iter__ = MagicMock(return_value=iter([mock_page]))
        mock_doc.close = MagicMock()
        mock_fitz.open.return_value = mock_doc

        from job_agent.resume.parser import parse_resume
        result = await parse_resume(pdf_path, mock_claude)

    assert isinstance(result, ResumeData)
    assert result.contact.name == "John Doe"
    assert result.contact.email == "john@example.com"
    assert "Python" in result.skills
    assert len(result.experience) == 1
    assert result.raw_text != ""  # raw_text should be populated


@pytest.mark.asyncio
async def test_parse_resume_handles_claude_error(mock_claude, tmp_path):
    """parse_resume should propagate errors from Claude."""
    pdf_path = tmp_path / "bad.pdf"
    pdf_path.write_bytes(b"%PDF-1.4 fake")

    mock_claude.complete = AsyncMock(side_effect=Exception("API error"))

    with patch("job_agent.resume.parser.fitz") as mock_fitz:
        mock_doc = MagicMock()
        mock_page = MagicMock()
        mock_page.get_text.return_value = "Resume text"
        mock_doc.__iter__ = MagicMock(return_value=iter([mock_page]))
        mock_doc.close = MagicMock()
        mock_fitz.open.return_value = mock_doc

        from job_agent.resume.parser import parse_resume
        with pytest.raises(Exception, match="API error"):
            await parse_resume(pdf_path, mock_claude)
