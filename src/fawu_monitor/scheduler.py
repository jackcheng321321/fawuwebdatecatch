from __future__ import annotations

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from .logging_utils import get_logger


class SchedulerService:
    def __init__(self, settings, monitor_service) -> None:
        self.settings = settings
        self.monitor_service = monitor_service
        self.scheduler = AsyncIOScheduler(timezone=settings.app_timezone)
        self.is_running = False

    async def start(self) -> None:
        if self.is_running:
            return
        trigger = CronTrigger(
            hour=self.settings.schedule_hour,
            minute=self.settings.schedule_minute,
            timezone=self.settings.app_timezone,
        )
        self.scheduler.add_job(self._run_scheduled_job, trigger=trigger, id="daily-monitor", replace_existing=True)
        self.scheduler.start()
        self.is_running = True
        get_logger("scheduler").info("调度器已启动")

    async def shutdown(self) -> None:
        if not self.is_running:
            return
        self.scheduler.shutdown(wait=False)
        self.is_running = False
        get_logger("scheduler").info("调度器已关闭")

    async def _run_scheduled_job(self) -> None:
        logger = get_logger("scheduler")
        logger.info("开始执行定时任务")
        try:
            await self.monitor_service.run_all("scheduler", send_notification=True)
        except Exception as exc:
            logger.exception("定时任务执行失败：%s", exc)

    def next_run_time(self):
        job = self.scheduler.get_job("daily-monitor")
        return job.next_run_time if job else None
