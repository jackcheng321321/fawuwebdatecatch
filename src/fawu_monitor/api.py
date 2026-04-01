from __future__ import annotations

from fastapi import APIRouter, HTTPException

from .models import DebugSiteRunRequest, RunStatusResponse, RunTriggerRequest


def create_router(container) -> APIRouter:
    router = APIRouter()

    @router.get("/api/health")
    async def health() -> dict:
        snapshot = container.config_service.snapshot
        next_run = container.scheduler_service.next_run_time()
        return {
            "status": "ok",
            "app_name": container.settings.app_name,
            "sites_loaded": len(snapshot.sites),
            "config_issues": [issue.model_dump() for issue in snapshot.issues],
            "scheduler_running": container.scheduler_service.is_running,
            "next_run_at": next_run.isoformat() if next_run else None,
        }

    @router.get("/api/config/preview")
    async def preview_config() -> dict:
        snapshot = container.config_service.load()
        return snapshot.model_dump(mode="json")

    @router.post("/api/config/reload")
    async def reload_config() -> dict:
        snapshot = container.config_service.load()
        return {
            "message": "配置已重载",
            "sites_loaded": len(snapshot.sites),
            "issues": [issue.model_dump() for issue in snapshot.issues],
        }

    @router.post("/api/runs/trigger")
    async def trigger_run(request: RunTriggerRequest) -> dict:
        summary = await container.monitor_service.run_all("api", send_notification=request.send_notification)
        return summary.model_dump(mode="json")

    @router.post("/api/debug/site-run")
    async def debug_site_run(request: DebugSiteRunRequest) -> dict:
        try:
            summary = await container.monitor_service.run_single_site(
                site_name=request.site_name,
                send_notification=request.send_notification,
                force_browser=request.force_browser,
            )
            return summary.model_dump(mode="json")
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @router.get("/api/runs/{run_id}", response_model=RunStatusResponse)
    async def get_run(run_id: str) -> RunStatusResponse:
        payload = container.repository.get_run(run_id)
        if payload is None:
            raise HTTPException(status_code=404, detail="run_id 不存在")
        return RunStatusResponse(**payload)

    return router
