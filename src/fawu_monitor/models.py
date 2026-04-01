from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class FetchMode(str, Enum):
    AUTO = "auto"
    JINA = "jina"
    BROWSER = "browser"


class SiteConfig(BaseModel):
    row_number: int
    enabled: bool = True
    site_name: str
    list_url: str
    title_keywords: list[str] = Field(default_factory=list)
    content_keywords: list[str] = Field(default_factory=list)
    site_timezone: str = "Asia/Shanghai"
    list_fetch_mode: FetchMode = FetchMode.AUTO
    list_wait_selector: str | None = None
    list_target_selector: str | None = None
    detail_fetch_mode: FetchMode = FetchMode.AUTO
    detail_wait_selector: str | None = None
    detail_target_selector: str | None = None


class ConfigLoadIssue(BaseModel):
    row_number: int | None = None
    field_name: str | None = None
    message: str


class ConfigSnapshot(BaseModel):
    loaded_at: datetime
    excel_path: str
    sites: list[SiteConfig] = Field(default_factory=list)
    issues: list[ConfigLoadIssue] = Field(default_factory=list)


class FetchOptions(BaseModel):
    wait_selector: str | None = None
    target_selector: str | None = None
    remove_selector: str | None = None
    timeout_seconds: int = 30
    use_browser_engine: bool = True
    no_cache: bool = False


class PageContent(BaseModel):
    source: str
    url: str
    title: str | None = None
    published_time: str | None = None
    text_content: str
    raw_content: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class CandidateItem(BaseModel):
    site_name: str
    title: str
    url: str
    published_text: str | None = None
    published_at: datetime | None = None
    excerpt: str | None = None
    raw_source: str = "unknown"


class AiAnalysisResult(BaseModel):
    relevance_score: int
    relevance_level: str
    summary: str
    matched_keywords: list[str] = Field(default_factory=list)
    reasoning_brief: str


class ProcessedItem(BaseModel):
    site_name: str
    title: str
    url: str
    published_at: datetime
    title_matched: bool
    ai_result: AiAnalysisResult
    should_push: bool
    raw_source: str


class SiteRunStats(BaseModel):
    site_name: str
    candidates_total: int = 0
    today_items: int = 0
    title_matched_items: int = 0
    analyzed_items: int = 0
    pushable_items: int = 0
    list_fetch_source: str = "unknown"
    detail_fetch_sources: list[str] = Field(default_factory=list)
    error_message: str | None = None


class RunSummary(BaseModel):
    run_id: str
    trigger_source: str
    started_at: datetime
    finished_at: datetime | None = None
    sites_total: int = 0
    pushable_items: int = 0
    pushed_items: int = 0
    site_stats: list[SiteRunStats] = Field(default_factory=list)
    message: str = ""


class RunTriggerRequest(BaseModel):
    send_notification: bool = True


class DebugSiteRunRequest(BaseModel):
    site_name: str
    send_notification: bool = False
    force_browser: bool = False


class RunStatusResponse(BaseModel):
    run_id: str
    status: str
    trigger_source: str
    scope: str
    started_at: str
    finished_at: str | None = None
    summary: dict[str, Any] = Field(default_factory=dict)
    items: list[dict[str, Any]] = Field(default_factory=list)
