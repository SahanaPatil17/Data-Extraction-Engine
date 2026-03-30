"""
web_extractor.py
Large-scale web scraper using Playwright (async) with:
  - Headless operation
  - Retry logic with exponential backoff
  - Concurrent batch scraping
  - Full page scroll for lazy-loaded content
  - Structured metadata extraction (title, links, headings)
"""

import asyncio
import logging
import sys
import time
from typing import Optional
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout

# Windows requires WindowsProactorEventLoopPolicy for Playwright subprocess support
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

logger = logging.getLogger(__name__)

# --------------------------------------------------------------------------- #
#  Config
# --------------------------------------------------------------------------- #

MAX_RETRIES = 3
BASE_BACKOFF = 2          # seconds; doubles each retry
GOTO_TIMEOUT = 60_000     # ms
IDLE_TIMEOUT = 10_000     # ms – wait for network to go quiet
MAX_CONCURRENT = 5        # parallel browser tabs


# --------------------------------------------------------------------------- #
#  Single-page extraction (async)
# --------------------------------------------------------------------------- #

async def _extract_single(page, url: str) -> dict:
    """Navigate to *url* and return a structured dict of scraped content."""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            await page.goto(url, timeout=GOTO_TIMEOUT, wait_until="domcontentloaded")

            # Wait for network to settle (JS rendering)
            try:
                await page.wait_for_load_state("networkidle", timeout=IDLE_TIMEOUT)
            except PlaywrightTimeout:
                logger.warning("networkidle timed out for %s — continuing anyway", url)

            # Scroll to bottom for lazy-loaded content
            await page.evaluate(
                """
                async () => {
                    await new Promise(resolve => {
                        let totalHeight = 0;
                        const distance = 400;
                        const timer = setInterval(() => {
                            window.scrollBy(0, distance);
                            totalHeight += distance;
                            if (totalHeight >= document.body.scrollHeight) {
                                clearInterval(timer);
                                resolve();
                            }
                        }, 80);
                    });
                }
                """
            )

            # --- Core text ---
            body_text = await page.locator("body").inner_text()

            # --- Structured metadata ---
            title = await page.title()

            headings = await page.evaluate(
                """
                () => Array.from(document.querySelectorAll('h1,h2,h3'))
                         .map(el => ({level: el.tagName, text: el.innerText.trim()}))
                         .filter(h => h.text.length > 0)
                         .slice(0, 50)
                """
            )

            links = await page.evaluate(
                """
                () => Array.from(document.querySelectorAll('a[href]'))
                         .map(a => ({text: a.innerText.trim(), href: a.href}))
                         .filter(l => l.text.length > 0 && l.href.startsWith('http'))
                         .slice(0, 100)
                """
            )

            paragraphs = await page.evaluate(
                """
                () => Array.from(document.querySelectorAll('p'))
                         .map(p => p.innerText.trim())
                         .filter(t => t.length > 30)
                         .slice(0, 200)
                """
            )

            return {
                "url": url,
                "title": title,
                "body_text": body_text,
                "headings": headings,
                "paragraphs": paragraphs,
                "links": links,
                "scraped_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "error": None,
            }

        except Exception as exc:
            if attempt < MAX_RETRIES:
                backoff = BASE_BACKOFF ** attempt
                logger.warning(
                    "Attempt %d/%d failed for %s (%s). Retrying in %ds …",
                    attempt, MAX_RETRIES, url, exc, backoff,
                )
                await asyncio.sleep(backoff)
            else:
                logger.error("All retries exhausted for %s: %s", url, exc)
                return {
                    "url": url,
                    "title": None,
                    "body_text": "",
                    "headings": [],
                    "paragraphs": [],
                    "links": [],
                    "scraped_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    "error": str(exc),
                }


# --------------------------------------------------------------------------- #
#  Batch extraction (async, concurrent)
# --------------------------------------------------------------------------- #

async def _extract_batch_async(urls: list[str]) -> list[dict]:
    """Scrape multiple URLs concurrently, up to MAX_CONCURRENT at a time."""
    semaphore = asyncio.Semaphore(MAX_CONCURRENT)
    results = []

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 900},
            java_script_enabled=True,
        )

        async def bounded_extract(url: str) -> dict:
            async with semaphore:
                page = await context.new_page()
                try:
                    return await _extract_single(page, url)
                finally:
                    await page.close()

        tasks = [bounded_extract(u) for u in urls]
        results = await asyncio.gather(*tasks)

        await context.close()
        await browser.close()

    return list(results)


# --------------------------------------------------------------------------- #
#  Public API (sync wrappers)
# --------------------------------------------------------------------------- #

def extract_web(url: str) -> dict:
    """Scrape a single URL. Returns a structured dict."""
    logger.info("Web extraction started: %s", url)
    results = asyncio.run(_extract_batch_async([url]))
    return results[0]


def extract_web_batch(urls: list[str]) -> list[dict]:
    """
    Scrape multiple URLs concurrently.
    Returns a list of structured dicts (one per URL).
    """
    logger.info("Batch web extraction started: %d URLs", len(urls))
    return asyncio.run(_extract_batch_async(urls))
