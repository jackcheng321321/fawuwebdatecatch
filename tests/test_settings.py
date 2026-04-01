from __future__ import annotations

from pathlib import Path

from fawu_monitor.settings import Settings


def test_settings_resolve_relative_paths_from_cwd(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    settings = Settings(
        DATA_DIR="./data",
        LOGS_DIR="./logs",
        STORAGE_DIR="./storage",
        ARTIFACTS_DIR="./artifacts",
        CONFIG_EXCEL_PATH="./data/site_configs.xlsx",
        SQLITE_PATH="./storage/monitor.db",
    )

    assert settings.data_dir == (tmp_path / "data").resolve()
    assert settings.logs_dir == (tmp_path / "logs").resolve()
    assert settings.storage_dir == (tmp_path / "storage").resolve()
    assert settings.artifacts_dir == (tmp_path / "artifacts").resolve()
    assert settings.config_excel_path == (tmp_path / "data" / "site_configs.xlsx").resolve()
    assert settings.sqlite_path == (tmp_path / "storage" / "monitor.db").resolve()
