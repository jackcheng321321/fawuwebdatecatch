from __future__ import annotations

import re
from datetime import datetime
from html import unescape
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from dateparser import parse as parse_date
from dateparser.search import search_dates

from .models import CandidateItem

MARKDOWN_LINK_RE = re.compile(r"\[(?P<title>[^\]]{2,300})\]\((?P<url>[^)]+)\)")


def normalize_url(base_url: str, raw_url: str) -> str:
    return urljoin(base_url, raw_url.strip())


def keyword_match(text: str, keywords: list[str]) -> bool:
    if not keywords:
        return True
    lowered = text.lower()
    return any(keyword.lower() in lowered for keyword in keywords)


def parse_published_at(raw_text: str | None, site_timezone: str, now: datetime) -> datetime | None:
    if not raw_text:
        return None
    cleaned = unescape(str(raw_text)).strip()
    if not cleaned:
        return None

    settings = {
        "TIMEZONE": site_timezone,
        "TO_TIMEZONE": site_timezone,
        "RETURN_AS_TIMEZONE_AWARE": True,
        "PREFER_DAY_OF_MONTH": "first",
        "RELATIVE_BASE": now,
    }
    parsed = parse_date(cleaned, languages=["zh", "en"], settings=settings)
    if parsed is not None:
        return parsed

    found = search_dates(cleaned, languages=["zh", "en"], settings=settings)
    if found:
        return found[0][1]
    return None


def is_today_in_site_timezone(published_at: datetime, now: datetime) -> bool:
    return published_at.date() == now.date()


def truncate_text(text: str, limit: int) -> str:
    compact = " ".join(text.split())
    return compact if len(compact) <= limit else compact[: limit - 3] + "..."


def calculate_completeness(items: list[CandidateItem]) -> float:
    if not items:
        return 0.0
    completed = 0
    for item in items:
        completed += 1 if item.title else 0
        completed += 1 if item.url else 0
        completed += 1 if item.published_at else 0
    return completed / (len(items) * 3)


def candidates_from_structured_payload(
    site_name: str,
    base_url: str,
    payload: dict,
    site_timezone: str,
    now: datetime,
) -> list[CandidateItem]:
    result: list[CandidateItem] = []
    items = payload.get("items", [])
    for item in items:
        title = str(item.get("title", "")).strip()
        raw_url = str(item.get("url", "")).strip()
        published_text = str(item.get("published_at", "")).strip()
        if not title or not raw_url:
            continue
        result.append(
            CandidateItem(
                site_name=site_name,
                title=title,
                url=normalize_url(base_url, raw_url),
                published_text=published_text or None,
                published_at=parse_published_at(published_text, site_timezone, now),
                excerpt=str(item.get("excerpt", "")).strip() or None,
                raw_source="jina-structured",
            )
        )
    return deduplicate_candidates(result)


def candidates_from_markdown(
    site_name: str,
    base_url: str,
    markdown: str,
    site_timezone: str,
    now: datetime,
    raw_source: str = "jina-markdown",
) -> list[CandidateItem]:
    result: list[CandidateItem] = []
    for line in markdown.splitlines():
        line = line.strip()
        if not line:
            continue
        date_candidate = parse_published_at(line, site_timezone, now)
        for match in MARKDOWN_LINK_RE.finditer(line):
            title = match.group("title").strip()
            url = normalize_url(base_url, match.group("url"))
            if len(title) < 4:
                continue
            result.append(
                CandidateItem(
                    site_name=site_name,
                    title=title,
                    url=url,
                    published_text=line if date_candidate else None,
                    published_at=date_candidate,
                    excerpt=truncate_text(line, 180),
                    raw_source=raw_source,
                )
            )
    return deduplicate_candidates(result)


def _nearest_date_text(element) -> str | None:
    candidates: list[str] = []
    for attr in ("datetime", "title", "data-time", "data-date", "data-created"):
        if element.has_attr(attr):
            candidates.append(str(element.attrs[attr]))
    parent = element.parent
    depth = 0
    while parent is not None and depth < 3:
        text = parent.get_text(" ", strip=True)
        if text:
            candidates.append(text)
        for time_tag in parent.find_all("time"):
            candidates.append(time_tag.get("datetime") or time_tag.get_text(" ", strip=True))
        parent = parent.parent
        depth += 1
    return next((item for item in candidates if item), None)


def candidates_from_html(
    site_name: str,
    base_url: str,
    html: str,
    site_timezone: str,
    now: datetime,
) -> list[CandidateItem]:
    soup = BeautifulSoup(html, "html.parser")
    result: list[CandidateItem] = []
    for anchor in soup.select("a[href]"):
        title = anchor.get_text(" ", strip=True)
        href = anchor.get("href", "").strip()
        if not href or href.startswith("#") or href.startswith("javascript:"):
            continue
        if len(title) < 4:
            continue
        date_text = _nearest_date_text(anchor)
        result.append(
            CandidateItem(
                site_name=site_name,
                title=title,
                url=normalize_url(base_url, href),
                published_text=date_text,
                published_at=parse_published_at(date_text, site_timezone, now),
                excerpt=truncate_text(anchor.parent.get_text(" ", strip=True), 180) if anchor.parent else None,
                raw_source="browser-html",
            )
        )
    return deduplicate_candidates(result)


def deduplicate_candidates(items: list[CandidateItem]) -> list[CandidateItem]:
    seen: set[tuple[str, str]] = set()
    result: list[CandidateItem] = []
    for item in items:
        key = (item.title, item.url)
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
    return result
