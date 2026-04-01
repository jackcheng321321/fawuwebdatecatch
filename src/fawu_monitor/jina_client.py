from __future__ import annotations

import json
from typing import Any

import httpx

from .models import FetchOptions, PageContent
from .settings import Settings


class JinaClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client = httpx.AsyncClient(timeout=settings.jina_timeout_seconds)

    async def close(self) -> None:
        await self._client.aclose()

    async def fetch_page(
        self,
        url: str,
        options: FetchOptions,
        structured_schema: dict[str, Any] | None = None,
        instruction: str | None = None,
    ) -> PageContent:
        request_url = self._build_request_url(url)
        headers = self._build_headers(options, structured_schema, instruction)
        response = await self._client.get(request_url, headers=headers)
        response.raise_for_status()
        raw_text = response.text

        if structured_schema:
            payload = json.loads(raw_text)
            return PageContent(
                source="jina-structured",
                url=url,
                title=payload.get("title"),
                published_time=payload.get("published_time"),
                text_content=raw_text,
                raw_content=raw_text,
                metadata={"payload": payload},
            )

        title = None
        source_url = url
        published_time = None
        body_lines: list[str] = []
        in_markdown = False
        warnings: list[str] = []

        for line in raw_text.splitlines():
            if line.startswith("Title:"):
                title = line.replace("Title:", "", 1).strip()
                continue
            if line.startswith("URL Source:"):
                source_url = line.replace("URL Source:", "", 1).strip()
                continue
            if line.startswith("Published Time:"):
                published_time = line.replace("Published Time:", "", 1).strip()
                continue
            if line.startswith("Warning:"):
                warnings.append(line.replace("Warning:", "", 1).strip())
                continue
            if line.strip() == "Markdown Content:":
                in_markdown = True
                continue
            if in_markdown:
                body_lines.append(line)

        body = "\n".join(body_lines).strip() if body_lines else raw_text
        return PageContent(
            source="jina",
            url=source_url,
            title=title,
            published_time=published_time,
            text_content=body,
            raw_content=raw_text,
            metadata={
                "warnings": warnings,
                "cached_snapshot": any("cached snapshot" in item.lower() for item in warnings),
            },
        )

    def _build_request_url(self, url: str) -> str:
        base = self.settings.jina_base_url.rstrip("/")
        return f"{base}/{url}"

    def _build_headers(
        self,
        options: FetchOptions,
        structured_schema: dict[str, Any] | None,
        instruction: str | None,
    ) -> dict[str, str]:
        headers: dict[str, str] = {}
        if self.settings.jina_api_key:
            headers["Authorization"] = f"Bearer {self.settings.jina_api_key}"
        if options.use_browser_engine:
            headers["X-Engine"] = "browser"
        if options.wait_selector:
            headers["X-Wait-For-Selector"] = options.wait_selector
        if options.target_selector:
            headers["X-Target-Selector"] = options.target_selector
        if options.remove_selector:
            headers["X-Remove-Selector"] = options.remove_selector
        if options.timeout_seconds:
            headers["X-Timeout"] = str(options.timeout_seconds)
        if options.no_cache:
            headers["X-No-Cache"] = "true"
        if structured_schema:
            headers["X-Respond-With"] = "readerlm-v2"
            headers["X-JSON-Schema"] = json.dumps(structured_schema, ensure_ascii=False)
        if instruction:
            headers["X-Instruction"] = instruction
        return headers
