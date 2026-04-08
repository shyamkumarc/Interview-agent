"""FastAPI application factory, lifespan, and router registration."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

load_dotenv()

from job_agent.database.db import init_db
from job_agent.scraper.browser import start_browser, stop_browser

# ── Jinja2 templates (module-level singleton for use in routes) ───────────────
TEMPLATES_DIR = Path(__file__).parent / "web" / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

# Custom Jinja2 filters
templates.env.filters["basename"] = lambda p: Path(p).name if p else ""


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: init DB + Playwright browser. Shutdown: close browser."""
    await init_db()
    try:
        await start_browser()
    except Exception as e:
        print(f"[WARN] Could not start Playwright browser: {e}")
    yield
    await stop_browser()


def create_app() -> FastAPI:
    app = FastAPI(
        title="Job Application Agent",
        description="AI-powered job application agent",
        version="0.1.0",
        lifespan=lifespan,
    )

    # ── Static files ──────────────────────────────────────────────────────────
    static_dir = Path(__file__).parent / "web" / "static"
    static_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    # ── Output PDF serving ────────────────────────────────────────────────────
    output_dir = Path("output/tailored")
    output_dir.mkdir(parents=True, exist_ok=True)

    @app.get("/output/tailored/{filename}")
    async def serve_pdf(filename: str):
        path = output_dir / filename
        if not path.exists() or not path.suffix == ".pdf":
            from fastapi import HTTPException
            raise HTTPException(status_code=404)
        return FileResponse(str(path), media_type="application/pdf")

    # ── Routers ───────────────────────────────────────────────────────────────
    from job_agent.web.routes import apply, dashboard, jobs, scan, setup
    app.include_router(setup.router)
    app.include_router(scan.router)
    app.include_router(jobs.router)
    app.include_router(apply.router)
    app.include_router(dashboard.router)

    return app


app = create_app()


def main():
    import uvicorn
    uvicorn.run("job_agent.server:app", host="0.0.0.0", port=8000, reload=True)


if __name__ == "__main__":
    main()
