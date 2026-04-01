from __future__ import annotations

from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _base_dir() -> Path:
    # Relative paths should follow the process working directory.
    # In local development this is the project root, and in Docker it is /app.
    return Path.cwd().resolve()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="fawuwebdatecatch", alias="APP_NAME")
    app_host: str = Field(default="0.0.0.0", alias="APP_HOST")
    app_port: int = Field(default=3010, alias="APP_PORT")
    app_timezone: str = Field(default="Asia/Shanghai", alias="APP_TIMEZONE")
    schedule_hour: int = Field(default=9, alias="SCHEDULE_HOUR")
    schedule_minute: int = Field(default=10, alias="SCHEDULE_MINUTE")

    data_dir: Path = Field(default=Path("./data"), alias="DATA_DIR")
    logs_dir: Path = Field(default=Path("./logs"), alias="LOGS_DIR")
    storage_dir: Path = Field(default=Path("./storage"), alias="STORAGE_DIR")
    artifacts_dir: Path = Field(default=Path("./artifacts"), alias="ARTIFACTS_DIR")
    config_excel_path: Path = Field(default=Path("./data/site_configs.xlsx"), alias="CONFIG_EXCEL_PATH")
    sqlite_path: Path = Field(default=Path("./storage/monitor.db"), alias="SQLITE_PATH")

    jina_base_url: str = Field(default="https://r.jina.ai/", alias="JINA_BASE_URL")
    jina_api_key: str = Field(default="", alias="JINA_API_KEY")
    jina_timeout_seconds: int = Field(default=30, alias="JINA_TIMEOUT_SECONDS")
    jina_force_no_cache_for_debug: bool = Field(default=True, alias="JINA_FORCE_NO_CACHE_FOR_DEBUG")

    deepseek_base_url: str = Field(default="https://api.deepseek.com", alias="DEEPSEEK_BASE_URL")
    deepseek_api_key: str = Field(default="", alias="DEEPSEEK_API_KEY")
    deepseek_model: str = Field(default="deepseek-chat", alias="DEEPSEEK_MODEL")
    deepseek_timeout_seconds: int = Field(default=90, alias="DEEPSEEK_TIMEOUT_SECONDS")
    deepseek_max_tokens: int = Field(default=800, alias="DEEPSEEK_MAX_TOKENS")

    feishu_webhook_url: str = Field(default="", alias="FEISHU_WEBHOOK_URL")
    feishu_sign_secret: str = Field(default="", alias="FEISHU_SIGN_SECRET")
    feishu_required_keyword: str = Field(default="", alias="FEISHU_REQUIRED_KEYWORD")

    playwright_timeout_seconds: int = Field(default=30, alias="PLAYWRIGHT_TIMEOUT_SECONDS")
    playwright_headless: bool = Field(default=True, alias="PLAYWRIGHT_HEADLESS")

    @field_validator(
        "data_dir",
        "logs_dir",
        "storage_dir",
        "artifacts_dir",
        "config_excel_path",
        "sqlite_path",
        mode="before",
    )
    @classmethod
    def _resolve_path(cls, value: str | Path) -> Path:
        path = Path(value)
        if path.is_absolute():
            return path
        return (_base_dir() / path).resolve()

    def ensure_directories(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)


def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_directories()
    return settings
