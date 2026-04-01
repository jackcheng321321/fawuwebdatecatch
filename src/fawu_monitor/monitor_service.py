from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from .browser_client import BrowserClient
from .config_service import ConfigService
from .database import Repository
from .deepseek_client import DeepSeekClient
from .extraction import (
    calculate_completeness,
    candidates_from_html,
    candidates_from_markdown,
    candidates_from_structured_payload,
    is_today_in_site_timezone,
    keyword_match,
)
from .feishu_client import FeishuNotifier
from .jina_client import JinaClient
from .logging_utils import get_logger
from .models import CandidateItem, FetchMode, FetchOptions, ProcessedItem, RunSummary, SiteConfig, SiteRunStats
from .settings import Settings

LIST_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "published_time": {"type": "string"},
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "url": {"type": "string"},
                    "published_at": {"type": "string"},
                    "excerpt": {"type": "string"},
                },
                "required": ["title", "url", "published_at"],
            },
        },
    },
    "required": ["items"],
}

LIST_INSTRUCTION = (
    "提取页面中可见的帖子或文章列表。"
    "只保留真正的内容项，不要提取导航、登录、广告、评论入口。"
    "每条记录输出 title、url、published_at、excerpt。"
)


class ArtifactManager:
    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir

    def save_text(self, run_id: str, site_name: str, file_name: str, content: str) -> Path:
        date_segment = datetime.now().strftime("%Y-%m-%d")
        folder = self.base_dir / date_segment / run_id / site_name
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / file_name
        path.write_text(content, encoding="utf-8")
        return path


class MonitorService:
    def __init__(
        self,
        settings: Settings,
        config_service: ConfigService,
        repository: Repository,
        jina_client: JinaClient,
        browser_client: BrowserClient,
        deepseek_client: DeepSeekClient,
        notifier: FeishuNotifier,
    ) -> None:
        self.settings = settings
        self.config_service = config_service
        self.repository = repository
        self.jina_client = jina_client
        self.browser_client = browser_client
        self.deepseek_client = deepseek_client
        self.notifier = notifier
        self.artifacts = ArtifactManager(settings.artifacts_dir)

    async def run_all(self, trigger_source: str, send_notification: bool = True) -> RunSummary:
        snapshot = self.config_service.load()
        run_id = uuid.uuid4().hex
        self.repository.create_run(run_id, trigger_source, "all")
        logger = get_logger("monitor.run_all", run_id=run_id)
        logger.info("开始执行全量抓取任务")

        enabled_sites = [site for site in snapshot.sites if site.enabled]
        summary = RunSummary(
            run_id=run_id,
            trigger_source=trigger_source,
            started_at=datetime.now(),
            sites_total=len(enabled_sites),
        )

        processed_items: list[ProcessedItem] = []
        try:
            for site in enabled_sites:
                try:
                    site_result, site_items = await self._run_site(run_id, site)
                    summary.site_stats.append(site_result)
                    processed_items.extend(site_items)
                except Exception as exc:
                    logger.exception("站点执行失败：%s", exc, extra={"site": site.site_name})
                    summary.site_stats.append(SiteRunStats(site_name=site.site_name, error_message=str(exc)))

            summary.pushable_items = len([item for item in processed_items if item.should_push])
            if send_notification:
                summary.pushed_items = await self._push_items(run_id, processed_items)
            summary.finished_at = datetime.now()
            summary.message = "执行完成"
            self.repository.finish_run(run_id, "success", summary.model_dump(mode="json"))
            logger.info("全量抓取完成，待推送=%s，已推送=%s", summary.pushable_items, summary.pushed_items)
            return summary
        except Exception as exc:
            summary.finished_at = datetime.now()
            summary.message = f"执行失败：{exc}"
            self.repository.finish_run(run_id, "failed", summary.model_dump(mode="json"), str(exc))
            logger.exception("全量抓取失败：%s", exc)
            raise

    async def run_single_site(self, site_name: str, send_notification: bool = False, force_browser: bool = False) -> RunSummary:
        snapshot = self.config_service.load()
        matched_site = next((site for site in snapshot.sites if site.site_name == site_name), None)
        if matched_site is None:
            raise ValueError(f"未找到站点：{site_name}")
        if force_browser:
            matched_site = matched_site.model_copy(
                update={"list_fetch_mode": FetchMode.BROWSER, "detail_fetch_mode": FetchMode.BROWSER}
            )

        run_id = uuid.uuid4().hex
        self.repository.create_run(run_id, "debug", site_name)
        site_stats, processed_items = await self._run_site(run_id, matched_site)
        pushed_items = await self._push_items(run_id, processed_items) if send_notification else 0
        summary = RunSummary(
            run_id=run_id,
            trigger_source="debug",
            started_at=datetime.now(),
            finished_at=datetime.now(),
            sites_total=1,
            pushable_items=len([item for item in processed_items if item.should_push]),
            pushed_items=pushed_items,
            site_stats=[site_stats],
            message="调试执行完成",
        )
        self.repository.finish_run(run_id, "success", summary.model_dump(mode="json"))
        return summary

    async def _run_site(self, run_id: str, site: SiteConfig) -> tuple[SiteRunStats, list[ProcessedItem]]:
        now = datetime.now(ZoneInfo(site.site_timezone))
        logger = get_logger("monitor.site", run_id=run_id, site=site.site_name)
        stats = SiteRunStats(site_name=site.site_name)
        logger.info("站点开始处理，列表URL=%s", site.list_url)
        candidates, list_source = await self._load_list_candidates(run_id, site, now)
        stats.list_fetch_source = list_source
        stats.candidates_total = len(candidates)
        logger.info("列表提取结果，数量=%s，来源=%s", len(candidates), list_source)

        processed_items: list[ProcessedItem] = []
        today_items = [item for item in candidates if item.published_at and is_today_in_site_timezone(item.published_at, now)]
        stats.today_items = len(today_items)
        logger.info("时间过滤结果，今天内容=%s", stats.today_items)

        title_matched_items = [item for item in today_items if keyword_match(item.title, site.title_keywords)]
        stats.title_matched_items = len(title_matched_items)
        logger.info("标题过滤结果，命中=%s", stats.title_matched_items)

        for candidate in title_matched_items:
            detail_page = await self._load_detail_page(run_id, site, candidate)
            stats.detail_fetch_sources.append(detail_page.source)
            logger.info("详情抓取方式=%s，URL=%s", detail_page.source, candidate.url)

            ai_result = await self.deepseek_client.analyze_content(
                site_name=site.site_name,
                title=candidate.title,
                published_at=candidate.published_at.isoformat(),
                content_keywords=site.content_keywords,
                content=detail_page.text_content,
            )
            logger.info(
                "AI 结果，score=%s，level=%s，summary=%s",
                ai_result.relevance_score,
                ai_result.relevance_level,
                ai_result.summary,
            )

            processed = ProcessedItem(
                site_name=site.site_name,
                title=candidate.title,
                url=candidate.url,
                published_at=candidate.published_at,
                title_matched=True,
                ai_result=ai_result,
                should_push=True,
                raw_source=detail_page.source,
            )
            processed_items.append(processed)
            stats.analyzed_items += 1
            stats.pushable_items += 1
            self.repository.insert_item(
                {
                    "run_id": run_id,
                    "site_name": processed.site_name,
                    "detail_url": processed.url,
                    "title": processed.title,
                    "published_at": processed.published_at.isoformat(),
                    "title_matched": processed.title_matched,
                    "ai_relevance_score": processed.ai_result.relevance_score,
                    "ai_relevance_level": processed.ai_result.relevance_level,
                    "ai_summary": processed.ai_result.summary,
                    "reasoning_brief": processed.ai_result.reasoning_brief,
                    "should_push": processed.should_push,
                    "push_status": "pending",
                    "raw_source": processed.raw_source,
                }
            )
        return stats, processed_items

    async def _load_list_candidates(self, run_id: str, site: SiteConfig, now: datetime) -> tuple[list[CandidateItem], str]:
        options = FetchOptions(
            wait_selector=site.list_wait_selector,
            target_selector=site.list_target_selector,
            timeout_seconds=self.settings.jina_timeout_seconds,
            use_browser_engine=True,
            no_cache=False,
        )

        if site.list_fetch_mode != FetchMode.BROWSER:
            try:
                structured_page = await self.jina_client.fetch_page(
                    site.list_url,
                    options,
                    structured_schema=LIST_SCHEMA,
                    instruction=LIST_INSTRUCTION,
                )
                payload = structured_page.metadata.get("payload", {})
                candidates = candidates_from_structured_payload(site.site_name, site.list_url, payload, site.site_timezone, now)
                completeness = calculate_completeness(candidates)
                if candidates and completeness >= 0.7:
                    return candidates, structured_page.source

                self.artifacts.save_text(run_id, site.site_name, "list_jina_structured.json", json.dumps(payload, ensure_ascii=False, indent=2))

                markdown_page = await self.jina_client.fetch_page(site.list_url, options)
                candidates = candidates_from_markdown(site.site_name, site.list_url, markdown_page.text_content, site.site_timezone, now)
                completeness = calculate_completeness(candidates)
                if candidates and completeness >= 0.7:
                    return candidates, markdown_page.source

                self.artifacts.save_text(run_id, site.site_name, "list_jina_markdown.txt", markdown_page.raw_content)
            except Exception as exc:
                self.artifacts.save_text(run_id, site.site_name, "list_jina_error.txt", str(exc))

        browser_page = await self.browser_client.fetch_page(
            site.list_url,
            FetchOptions(
                wait_selector=site.list_wait_selector,
                target_selector=site.list_target_selector,
                timeout_seconds=self.settings.playwright_timeout_seconds,
                use_browser_engine=False,
            ),
        )
        candidates = candidates_from_html(site.site_name, site.list_url, browser_page.raw_content, site.site_timezone, now)
        if not candidates:
            candidates = candidates_from_markdown(site.site_name, site.list_url, browser_page.text_content, site.site_timezone, now, raw_source="browser-text")
        if not candidates:
            self.artifacts.save_text(run_id, site.site_name, "list_browser_raw.html", browser_page.raw_content)
        return candidates, browser_page.source

    async def _load_detail_page(self, run_id: str, site: SiteConfig, candidate: CandidateItem):
        options = FetchOptions(
            wait_selector=site.detail_wait_selector,
            target_selector=site.detail_target_selector,
            timeout_seconds=self.settings.jina_timeout_seconds,
            use_browser_engine=True,
            no_cache=False,
        )
        if site.detail_fetch_mode != FetchMode.BROWSER:
            try:
                detail_page = await self.jina_client.fetch_page(candidate.url, options)
                if self._detail_page_is_usable(detail_page.text_content):
                    return detail_page
                self.artifacts.save_text(run_id, site.site_name, f"detail_jina_{uuid.uuid4().hex[:8]}.txt", detail_page.raw_content)
            except Exception as exc:
                self.artifacts.save_text(run_id, site.site_name, f"detail_jina_error_{uuid.uuid4().hex[:8]}.txt", str(exc))

        browser_page = await self.browser_client.fetch_page(
            candidate.url,
            FetchOptions(
                wait_selector=site.detail_wait_selector,
                target_selector=site.detail_target_selector,
                timeout_seconds=self.settings.playwright_timeout_seconds,
                use_browser_engine=False,
            ),
        )
        if not self._detail_page_is_usable(browser_page.text_content):
            self.artifacts.save_text(run_id, site.site_name, f"detail_browser_{uuid.uuid4().hex[:8]}.html", browser_page.raw_content)
        return browser_page

    def _detail_page_is_usable(self, text_content: str) -> bool:
        compact = " ".join(text_content.split())
        if len(compact) < 300:
            return False
        suspicious = ["登录", "sign in", "javascript", "enable cookies"]
        lowered = compact.lower()
        return not any(marker in lowered for marker in suspicious)

    async def _push_items(self, run_id: str, processed_items: list[ProcessedItem]) -> int:
        pushable: list[ProcessedItem] = []
        for item in processed_items:
            push_date = item.published_at.strftime("%Y-%m-%d")
            if self.repository.has_pushed_today(item.url, push_date):
                continue
            pushable.append(item)

        if not pushable:
            return 0

        message_ids = await self.notifier.push_items(pushable, run_id)
        for item in pushable:
            self.repository.record_push(
                detail_url=item.url,
                push_date=item.published_at.strftime("%Y-%m-%d"),
                site_name=item.site_name,
                feishu_message_id=",".join(message_ids),
            )
        get_logger("monitor.push", run_id=run_id).info("推送结果，成功推送=%s", len(pushable))
        return len(pushable)
