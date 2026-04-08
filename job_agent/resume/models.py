"""Pydantic models for resume data."""

from __future__ import annotations

from pydantic import BaseModel


class ContactInfo(BaseModel):
    name: str
    email: str
    phone: str | None = None
    linkedin: str | None = None
    github: str | None = None
    location: str | None = None


class Experience(BaseModel):
    company: str
    title: str
    start_date: str  # e.g. "2021-03"
    end_date: str | None = None  # None = current
    location: str | None = None
    bullets: list[str] = []


class Education(BaseModel):
    institution: str
    degree: str
    field: str | None = None
    graduation_year: int | None = None
    gpa: float | None = None


class Project(BaseModel):
    name: str
    description: str
    technologies: list[str] = []
    url: str | None = None


class ResumeData(BaseModel):
    contact: ContactInfo
    summary: str | None = None
    skills: list[str] = []
    experience: list[Experience] = []
    education: list[Education] = []
    projects: list[Project] = []
    certifications: list[str] = []
    raw_text: str = ""  # Full extracted text used verbatim in Claude prompts
