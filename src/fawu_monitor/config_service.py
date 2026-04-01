from __future__ import annotations

from datetime import datetime, timezone

from openpyxl import Workbook, load_workbook

from .models import ConfigLoadIssue, ConfigSnapshot, FetchMode, SiteConfig
from .settings import Settings

REQUIRED_HEADERS = ["站点名称", "列表URL", "标题关键词", "内容关键词"]
OPTIONAL_HEADERS = [
    "是否启用",
    "站点时区",
    "列表抓取方式",
    "列表等待选择器",
    "列表正文选择器",
    "详情抓取方式",
    "详情等待选择器",
    "详情正文选择器",
]
ALL_HEADERS = REQUIRED_HEADERS + OPTIONAL_HEADERS


def split_keywords(raw: str | None) -> list[str]:
    if raw is None:
        return []
    normalized = str(raw).replace("，", ",").replace("|", ",").replace("\n", ",")
    return [item.strip() for item in normalized.split(",") if item.strip()]


def parse_bool(raw: object, default: bool = True) -> bool:
    if raw is None or raw == "":
        return default
    text = str(raw).strip().lower()
    if text in {"1", "true", "yes", "y", "是", "启用", "enabled"}:
        return True
    if text in {"0", "false", "no", "n", "否", "禁用", "disabled"}:
        return False
    return default


class ConfigService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._snapshot: ConfigSnapshot | None = None

    @property
    def snapshot(self) -> ConfigSnapshot:
        if self._snapshot is None:
            self._snapshot = self.load()
        return self._snapshot

    def ensure_template(self) -> None:
        path = self.settings.config_excel_path
        if path.exists():
            return
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "sites"
        sheet.append(ALL_HEADERS)
        sheet.append(
            [
                "示例站点",
                "https://example.com/list",
                "关键词1,关键词2",
                "正文关键词1,正文关键词2",
                "否",
                "Asia/Shanghai",
                "auto",
                "",
                "",
                "auto",
                "",
                "",
            ]
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        workbook.save(path)

    def load(self) -> ConfigSnapshot:
        self.ensure_template()
        issues: list[ConfigLoadIssue] = []
        sites: list[SiteConfig] = []
        workbook = load_workbook(self.settings.config_excel_path, data_only=True)
        if "sites" not in workbook.sheetnames:
            issues.append(ConfigLoadIssue(message="缺少工作表 sites"))
            return ConfigSnapshot(
                loaded_at=datetime.now(timezone.utc),
                excel_path=str(self.settings.config_excel_path),
                sites=[],
                issues=issues,
            )

        sheet = workbook["sites"]
        header_row = [str(cell.value).strip() if cell.value is not None else "" for cell in sheet[1]]
        header_map = {name: index for index, name in enumerate(header_row)}

        for header in REQUIRED_HEADERS:
            if header not in header_map:
                issues.append(ConfigLoadIssue(field_name=header, message=f"缺少必填列：{header}"))

        if issues:
            return ConfigSnapshot(
                loaded_at=datetime.now(timezone.utc),
                excel_path=str(self.settings.config_excel_path),
                sites=[],
                issues=issues,
            )

        for row_number, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
            if not any(value not in (None, "") for value in row):
                continue

            try:
                site_name = str(row[header_map["站点名称"]]).strip() if row[header_map["站点名称"]] is not None else ""
                list_url = str(row[header_map["列表URL"]]).strip() if row[header_map["列表URL"]] is not None else ""
                if not site_name:
                    raise ValueError("站点名称不能为空")
                if not list_url:
                    raise ValueError("列表URL不能为空")

                enabled = parse_bool(row[header_map.get("是否启用", -1)] if "是否启用" in header_map else None)
                site_timezone = str(row[header_map.get("站点时区", -1)] or self.settings.app_timezone).strip()

                list_mode_raw = str(row[header_map.get("列表抓取方式", -1)] or FetchMode.AUTO.value).strip().lower()
                detail_mode_raw = str(row[header_map.get("详情抓取方式", -1)] or FetchMode.AUTO.value).strip().lower()
                if list_mode_raw not in {mode.value for mode in FetchMode}:
                    raise ValueError(f"列表抓取方式非法：{list_mode_raw}")
                if detail_mode_raw not in {mode.value for mode in FetchMode}:
                    raise ValueError(f"详情抓取方式非法：{detail_mode_raw}")

                sites.append(
                    SiteConfig(
                        row_number=row_number,
                        enabled=enabled,
                        site_name=site_name,
                        list_url=list_url,
                        title_keywords=split_keywords(row[header_map["标题关键词"]]),
                        content_keywords=split_keywords(row[header_map["内容关键词"]]),
                        site_timezone=site_timezone or self.settings.app_timezone,
                        list_fetch_mode=FetchMode(list_mode_raw),
                        list_wait_selector=str(row[header_map["列表等待选择器"]]).strip() if header_map.get("列表等待选择器") is not None and row[header_map["列表等待选择器"]] else None,
                        list_target_selector=str(row[header_map["列表正文选择器"]]).strip() if header_map.get("列表正文选择器") is not None and row[header_map["列表正文选择器"]] else None,
                        detail_fetch_mode=FetchMode(detail_mode_raw),
                        detail_wait_selector=str(row[header_map["详情等待选择器"]]).strip() if header_map.get("详情等待选择器") is not None and row[header_map["详情等待选择器"]] else None,
                        detail_target_selector=str(row[header_map["详情正文选择器"]]).strip() if header_map.get("详情正文选择器") is not None and row[header_map["详情正文选择器"]] else None,
                    )
                )
            except Exception as exc:
                issues.append(ConfigLoadIssue(row_number=row_number, message=str(exc)))

        self._snapshot = ConfigSnapshot(
            loaded_at=datetime.now(timezone.utc),
            excel_path=str(self.settings.config_excel_path),
            sites=sites,
            issues=issues,
        )
        return self._snapshot
