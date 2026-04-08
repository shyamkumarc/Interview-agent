"""Playwright browser lifecycle manager."""

from __future__ import annotations

from playwright.async_api import Browser, BrowserContext, Page, async_playwright

_browser: Browser | None = None
_playwright_instance = None


async def start_browser() -> None:
    """Start the shared Playwright browser instance."""
    global _browser, _playwright_instance
    _playwright_instance = await async_playwright().start()
    _browser = await _playwright_instance.chromium.launch(headless=True)


async def stop_browser() -> None:
    """Stop the shared Playwright browser instance."""
    global _browser, _playwright_instance
    if _browser:
        await _browser.close()
        _browser = None
    if _playwright_instance:
        await _playwright_instance.stop()
        _playwright_instance = None


async def new_page() -> Page:
    """Create a new browser page with stealth settings."""
    if _browser is None:
        raise RuntimeError("Browser not started. Call start_browser() first.")

    context: BrowserContext = await _browser.new_context(
        viewport={"width": 1280, "height": 720},
        user_agent=(
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
    )
    page = await context.new_page()
    # Disable webdriver flag (basic bot detection evasion)
    await page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
    return page
