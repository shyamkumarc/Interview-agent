"""Integration tests for FastAPI routes."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport


@pytest_asyncio.fixture
async def client():
    """Async test client for the FastAPI app."""
    # Patch DB init and browser startup to avoid real connections
    with patch("job_agent.database.db.init_db", new_callable=AsyncMock), \
         patch("job_agent.scraper.browser.start_browser", new_callable=AsyncMock), \
         patch("job_agent.scraper.browser.stop_browser", new_callable=AsyncMock):
        from job_agent.server import app
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            yield ac


@pytest.mark.asyncio
async def test_setup_page_returns_200(client):
    """GET / should return 200 with setup page content."""
    response = await client.get("/")
    assert response.status_code == 200
    assert "Set Up Your Job Search" in response.text


@pytest.mark.asyncio
async def test_dashboard_page_returns_200(client):
    """GET /dashboard should return 200."""
    with patch("job_agent.database.repository.get_all_applications", new_callable=AsyncMock, return_value=[]):
        response = await client.get("/dashboard")
        assert response.status_code == 200
        assert "Dashboard" in response.text


@pytest.mark.asyncio
async def test_add_org_row_returns_html(client):
    """POST /orgs/add-row should return org row HTML."""
    response = await client.post("/orgs/add-row", data={"org_name[]": []})
    assert response.status_code == 200
    assert "org-row" in response.text
    assert "career_url" in response.text


@pytest.mark.asyncio
async def test_pdf_not_found_returns_404(client):
    """GET /output/tailored/nonexistent.pdf should return 404."""
    response = await client.get("/output/tailored/nonexistent_file_xyz.pdf")
    assert response.status_code == 404
