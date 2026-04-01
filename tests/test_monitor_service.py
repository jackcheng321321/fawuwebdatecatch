from __future__ import annotations

from datetime import datetime
from pathlib import Path

from fawu_monitor.config_service import ConfigService
from fawu_monitor.database import Database, Repository
from fawu_monitor.models import AiAnalysisResult, ConfigSnapshot, PageContent, SiteConfig
from fawu_monitor.monitor_service import MonitorService
from fawu_monitor.settings import Settings


class StubConfigService(ConfigService):
    def __init__(self, settings: Settings, sites: list[SiteConfig]) -> None:
        super().__init__(settings)
        self._sites = sites

    def load(self) -> ConfigSnapshot:
        snapshot = ConfigSnapshot(loaded_at=datetime.now(), excel_path=str(self.settings.config_excel_path), sites=self._sites, issues=[])
        self._snapshot = snapshot
        return snapshot


class StubJinaClient:
    async def fetch_page(self, url, options, structured_schema=None, instruction=None):
        if structured_schema:
            return PageContent(
                source="jina-structured",
                url=url,
                title="列表页",
                text_content="{}",
                raw_content="{}",
                metadata={
                    "payload": {
                        "items": [
                            {
                                "title": "法务处罚通报",
                                "url": "https://example.com/detail-1",
                                "published_at": "2026-04-01 09:00",
                                "excerpt": "这是一条摘要",
                            }
                        ]
                    }
                },
            )
        return PageContent(
            source="jina",
            url=url,
            title="详情页",
            text_content="这是一个足够长的正文。" * 30,
            raw_content="这是一个足够长的正文。" * 30,
            metadata={},
        )

    async def close(self):
        return None


class StubBrowserClient:
    async def start(self):
        return None

    async def close(self):
        return None

    async def fetch_page(self, url, options):
        return PageContent(source="browser", url=url, title="browser", text_content="", raw_content="", metadata={})


class StubDeepSeekClient:
    async def analyze_content(self, **kwargs):
        return AiAnalysisResult(
            relevance_score=88,
            relevance_level="高相关",
            summary="命中正文关键词",
            matched_keywords=["处罚"],
            reasoning_brief="正文明确提到处罚事项",
        )

    async def close(self):
        return None


class StubNotifier:
    def __init__(self):
        self.items = []

    async def push_items(self, items, run_id):
        self.items.extend(items)
        return [f"{run_id}-page-1"]

    async def close(self):
        return None


def build_settings(tmp_path: Path) -> Settings:
    settings = Settings(
        DATA_DIR=tmp_path / "data",
        LOGS_DIR=tmp_path / "logs",
        STORAGE_DIR=tmp_path / "storage",
        ARTIFACTS_DIR=tmp_path / "artifacts",
        CONFIG_EXCEL_PATH=tmp_path / "data" / "site_configs.xlsx",
        SQLITE_PATH=tmp_path / "storage" / "monitor.db",
    )
    settings.ensure_directories()
    return settings


async def test_monitor_service_runs_full_flow(tmp_path: Path):
    settings = build_settings(tmp_path)
    database = Database(settings.sqlite_path)
    database.init_schema()
    repository = Repository(database)
    site = SiteConfig(
        row_number=2,
        enabled=True,
        site_name="测试站点",
        list_url="https://example.com/list",
        title_keywords=["法务", "处罚"],
        content_keywords=["处罚"],
    )
    notifier = StubNotifier()
    service = MonitorService(
        settings=settings,
        config_service=StubConfigService(settings, [site]),
        repository=repository,
        jina_client=StubJinaClient(),
        browser_client=StubBrowserClient(),
        deepseek_client=StubDeepSeekClient(),
        notifier=notifier,
    )

    summary = await service.run_all("api", send_notification=True)

    assert summary.pushable_items == 1
    assert summary.pushed_items == 1
    stored = repository.get_run(summary.run_id)
    assert stored is not None
    assert len(stored["items"]) == 1
    assert notifier.items[0].title == "法务处罚通报"
