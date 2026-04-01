from __future__ import annotations

from playwright.async_api import Browser, Error as PlaywrightError, Page, async_playwright

from .models import FetchOptions, PageContent
from .settings import Settings


class BrowserClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._playwright = None
        self._browser: Browser | None = None

    async def start(self) -> None:
        if self._browser is not None:
            return
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(headless=self.settings.playwright_headless)

    async def close(self) -> None:
        if self._browser is not None:
            await self._browser.close()
        if self._playwright is not None:
            await self._playwright.stop()
        self._browser = None
        self._playwright = None

    async def fetch_page(self, url: str, options: FetchOptions) -> PageContent:
        if self._browser is None:
            await self.start()
        assert self._browser is not None
        page = await self._browser.new_page()
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=options.timeout_seconds * 1000)
            if options.wait_selector:
                await page.wait_for_selector(options.wait_selector, timeout=options.timeout_seconds * 1000)
            if options.remove_selector:
                await page.eval_on_selector_all(options.remove_selector, "(nodes) => nodes.forEach((node) => node.remove())")
            title = await page.title()
            content_text, raw_content = await self._get_content(page, options)
            published_time = await self._guess_published_time(page)
            return PageContent(
                source="browser",
                url=page.url,
                title=title,
                published_time=published_time,
                text_content=content_text,
                raw_content=raw_content,
                metadata={},
            )
        except PlaywrightError as exc:
            raise RuntimeError(f"Playwright 抓取失败：{exc}") from exc
        finally:
            await page.close()

    async def _get_content(self, page: Page, options: FetchOptions) -> tuple[str, str]:
        selector = options.target_selector or "body"
        locator = page.locator(selector).first
        count = await locator.count()
        if count > 0:
            text_content = await locator.inner_text()
            raw_content = await locator.inner_html()
            return text_content, raw_content
        text_content = await page.locator("body").inner_text()
        raw_content = await page.content()
        return text_content, raw_content

    async def _guess_published_time(self, page: Page) -> str | None:
        time_locator = page.locator("time").first
        if await time_locator.count() > 0:
            return await time_locator.get_attribute("datetime") or await time_locator.inner_text()
        return None
