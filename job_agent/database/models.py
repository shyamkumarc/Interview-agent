"""SQLAlchemy async ORM models."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class UserSession(Base):
    __tablename__ = "user_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    resume_path: Mapped[str | None] = mapped_column(String(500))
    resume_data_json: Mapped[str | None] = mapped_column(Text)  # serialized ResumeData
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    orgs: Mapped[list["OrgConfig"]] = relationship(back_populates="session", cascade="all, delete-orphan")
    scan_tasks: Mapped[list["ScanTask"]] = relationship(back_populates="session", cascade="all, delete-orphan")


class OrgConfig(Base):
    __tablename__ = "org_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("user_sessions.id"))
    name: Mapped[str] = mapped_column(String(200))
    career_url: Mapped[str] = mapped_column(String(1000))
    ats_hint: Mapped[str] = mapped_column(String(50), default="auto")
    username: Mapped[str] = mapped_column(String(200), default="")
    password_encrypted: Mapped[str] = mapped_column(Text, default="")
    filters_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    session: Mapped["UserSession"] = relationship(back_populates="orgs")


class ScanTask(Base):
    __tablename__ = "scan_tasks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)  # UUID
    session_id: Mapped[int] = mapped_column(ForeignKey("user_sessions.id"))
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|running|complete|error
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)

    session: Mapped["UserSession"] = relationship(back_populates="scan_tasks")
    applications: Mapped[list["Application"]] = relationship(back_populates="scan_task", cascade="all, delete-orphan")


class Application(Base):
    __tablename__ = "applications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    scan_task_id: Mapped[str] = mapped_column(ForeignKey("scan_tasks.id"))
    job_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)  # SHA256
    org_name: Mapped[str] = mapped_column(String(200))
    job_title: Mapped[str] = mapped_column(String(300))
    job_url: Mapped[str] = mapped_column(String(1000))
    match_score: Mapped[int] = mapped_column(Integer, default=0)
    reasoning_json: Mapped[str | None] = mapped_column(Text)   # {reasoning, matching_skills, gaps}
    status: Mapped[str] = mapped_column(String(30), default="shortlisted")
    # shortlisted | tailoring | review | approved | submitted | applied | rejected | interviewing
    tailored_resume_path: Mapped[str | None] = mapped_column(String(500))
    field_mappings_json: Mapped[str | None] = mapped_column(Text)
    applied_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    notes: Mapped[str | None] = mapped_column(Text)

    scan_task: Mapped["ScanTask"] = relationship(back_populates="applications")


class ScrapingCache(Base):
    __tablename__ = "scraping_cache"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    org_name: Mapped[str] = mapped_column(String(200))
    job_json: Mapped[str] = mapped_column(Text)
    cached_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime)
