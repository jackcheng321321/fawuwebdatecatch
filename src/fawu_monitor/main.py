from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from .api import create_router
from .browser_client import BrowserClient
from .config_service import ConfigService
from .database import Database, Repository
from .deepseek_client import DeepSeekClient
from .feishu_client import FeishuNotifier
from .jina_client import JinaClient
from .logging_utils import setup_logging
from .monitor_service import MonitorService
from .scheduler import SchedulerService
from .settings import get_settings


class AppContainer:
    def __init__(self) -> None:
        self.settings = get_settings()
        setup_logging(self.settings.logs_dir)

        self.config_service = ConfigService(self.settings)
        self.database = Database(self.settings.sqlite_path)
        self.database.init_schema()
        self.repository = Repository(self.database)

        self.jina_client = JinaClient(self.settings)
        self.browser_client = BrowserClient(self.settings)
        self.deepseek_client = DeepSeekClient(self.settings)
        self.notifier = FeishuNotifier(self.settings)

        self.monitor_service = MonitorService(
            settings=self.settings,
            config_service=self.config_service,
            repository=self.repository,
            jina_client=self.jina_client,
            browser_client=self.browser_client,
            deepseek_client=self.deepseek_client,
            notifier=self.notifier,
        )
        self.scheduler_service = SchedulerService(self.settings, self.monitor_service)

    async def startup(self) -> None:
        self.config_service.load()
        await self.browser_client.start()
        await self.scheduler_service.start()

    async def shutdown(self) -> None:
        await self.scheduler_service.shutdown()
        await self.browser_client.close()
        await self.jina_client.close()
        await self.deepseek_client.close()
        await self.notifier.close()


container = AppContainer()


@asynccontextmanager
async def lifespan(_: FastAPI):
    await container.startup()
    yield
    await container.shutdown()


app = FastAPI(title="fawuwebdatecatch", version="0.1.0", lifespan=lifespan)
app.include_router(create_router(container))
