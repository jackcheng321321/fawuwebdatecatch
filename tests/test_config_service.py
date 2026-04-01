from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook

from fawu_monitor.config_service import ConfigService
from fawu_monitor.settings import Settings


def build_settings(tmp_path: Path) -> Settings:
    return Settings(
        DATA_DIR=tmp_path / "data",
        LOGS_DIR=tmp_path / "logs",
        STORAGE_DIR=tmp_path / "storage",
        ARTIFACTS_DIR=tmp_path / "artifacts",
        CONFIG_EXCEL_PATH=tmp_path / "data" / "site_configs.xlsx",
        SQLITE_PATH=tmp_path / "storage" / "monitor.db",
    )


def test_config_service_reports_missing_required_headers(tmp_path: Path):
    settings = build_settings(tmp_path)
    settings.ensure_directories()

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "sites"
    sheet.append(["站点名称", "标题关键词"])
    workbook.save(settings.config_excel_path)

    service = ConfigService(settings)
    snapshot = service.load()

    assert snapshot.sites == []
    assert any("缺少必填列" in issue.message for issue in snapshot.issues)


def test_config_service_loads_valid_rows(tmp_path: Path):
    settings = build_settings(tmp_path)
    settings.ensure_directories()

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "sites"
    sheet.append(
        [
            "站点名称",
            "列表URL",
            "标题关键词",
            "内容关键词",
            "是否启用",
            "列表抓取方式",
            "详情抓取方式",
        ]
    )
    sheet.append(["测试站点", "https://example.com", "法务,合规", "处罚|行政", "是", "auto", "browser"])
    workbook.save(settings.config_excel_path)

    service = ConfigService(settings)
    snapshot = service.load()

    assert len(snapshot.sites) == 1
    assert snapshot.sites[0].site_name == "测试站点"
    assert snapshot.sites[0].title_keywords == ["法务", "合规"]
    assert snapshot.sites[0].content_keywords == ["处罚", "行政"]
