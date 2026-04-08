"""ATS-safe PDF resume generator using ReportLab."""

from __future__ import annotations

from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer

from job_agent.resume.models import ResumeData

_STYLES = getSampleStyleSheet()

_NAME = ParagraphStyle(
    "Name",
    parent=_STYLES["Normal"],
    fontSize=18,
    fontName="Helvetica-Bold",
    spaceAfter=4,
)
_CONTACT = ParagraphStyle(
    "Contact",
    parent=_STYLES["Normal"],
    fontSize=10,
    fontName="Helvetica",
    spaceAfter=6,
)
_SECTION_HEADER = ParagraphStyle(
    "SectionHeader",
    parent=_STYLES["Normal"],
    fontSize=11,
    fontName="Helvetica-Bold",
    spaceBefore=10,
    spaceAfter=4,
    textTransform="uppercase",
)
_BODY = ParagraphStyle(
    "Body",
    parent=_STYLES["Normal"],
    fontSize=10,
    fontName="Helvetica",
    spaceAfter=2,
)
_BULLET = ParagraphStyle(
    "Bullet",
    parent=_STYLES["Normal"],
    fontSize=10,
    fontName="Helvetica",
    leftIndent=14,
    spaceAfter=1,
    bulletIndent=6,
)
_BOLD_BODY = ParagraphStyle(
    "BoldBody",
    parent=_STYLES["Normal"],
    fontSize=10,
    fontName="Helvetica-Bold",
    spaceAfter=1,
)


def _hr() -> HRFlowable:
    return HRFlowable(width="100%", thickness=0.5, spaceAfter=4)


def _section(title: str) -> list:
    return [Paragraph(title, _SECTION_HEADER), _hr()]


def generate_pdf(resume: ResumeData, output_path: Path) -> Path:
    """Render ATS-friendly PDF from ResumeData. Returns the output path."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=letter,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )

    story = []

    # ── Header ───────────────────────────────────────────────────────────────
    story.append(Paragraph(resume.contact.name, _NAME))

    contact_parts = [resume.contact.email]
    if resume.contact.phone:
        contact_parts.append(resume.contact.phone)
    if resume.contact.linkedin:
        contact_parts.append(resume.contact.linkedin)
    if resume.contact.github:
        contact_parts.append(resume.contact.github)
    if resume.contact.location:
        contact_parts.append(resume.contact.location)
    story.append(Paragraph(" | ".join(contact_parts), _CONTACT))
    story.append(_hr())

    # ── Summary ───────────────────────────────────────────────────────────────
    if resume.summary:
        story += _section("Summary")
        story.append(Paragraph(resume.summary, _BODY))

    # ── Skills ────────────────────────────────────────────────────────────────
    if resume.skills:
        story += _section("Skills")
        story.append(Paragraph(", ".join(resume.skills), _BODY))

    # ── Experience ────────────────────────────────────────────────────────────
    if resume.experience:
        story += _section("Experience")
        for exp in resume.experience:
            end = exp.end_date or "Present"
            date_range = f"{exp.start_date} – {end}"
            loc = f" | {exp.location}" if exp.location else ""
            story.append(Paragraph(f"{exp.company} | {exp.title}{loc} | {date_range}", _BOLD_BODY))
            for bullet in exp.bullets:
                story.append(Paragraph(f"• {bullet}", _BULLET))
            story.append(Spacer(1, 4))

    # ── Education ─────────────────────────────────────────────────────────────
    if resume.education:
        story += _section("Education")
        for edu in resume.education:
            parts = [edu.institution, edu.degree]
            if edu.field:
                parts.append(edu.field)
            if edu.graduation_year:
                parts.append(str(edu.graduation_year))
            if edu.gpa:
                parts.append(f"GPA: {edu.gpa}")
            story.append(Paragraph(" | ".join(parts), _BODY))

    # ── Projects ──────────────────────────────────────────────────────────────
    if resume.projects:
        story += _section("Projects")
        for proj in resume.projects:
            tech = f" ({', '.join(proj.technologies)})" if proj.technologies else ""
            url = f" — {proj.url}" if proj.url else ""
            story.append(Paragraph(f"{proj.name}{tech}{url}", _BOLD_BODY))
            story.append(Paragraph(proj.description, _BULLET))

    # ── Certifications ────────────────────────────────────────────────────────
    if resume.certifications:
        story += _section("Certifications")
        for cert in resume.certifications:
            story.append(Paragraph(f"• {cert}", _BULLET))

    doc.build(story)
    return output_path
