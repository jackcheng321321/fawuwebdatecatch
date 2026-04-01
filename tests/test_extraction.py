from __future__ import annotations

from datetime import datetime

from fawu_monitor.extraction import (
    calculate_completeness,
    candidates_from_markdown,
    is_today_in_site_timezone,
    keyword_match,
    parse_published_at,
)


def test_parse_relative_chinese_time():
    now = datetime(2026, 4, 1, 12, 0, 0)
    parsed = parse_published_at("2小时前", "Asia/Shanghai", now)
    assert parsed is not None
    assert parsed.date().isoformat() == "2026-04-01"


def test_candidates_from_markdown_extracts_links_and_dates():
    now = datetime(2026, 4, 1, 12, 0, 0)
    markdown = "[测试标题](https://example.com/detail) 发布于 2026-04-01 10:00"
    items = candidates_from_markdown("测试站点", "https://example.com/list", markdown, "Asia/Shanghai", now)

    assert len(items) == 1
    assert items[0].title == "测试标题"
    assert items[0].published_at is not None
    assert calculate_completeness(items) == 1.0


def test_keyword_and_today_filters():
    now = datetime(2026, 4, 1, 12, 0, 0)
    published = parse_published_at("2026-04-01 09:00", "Asia/Shanghai", now)
    assert published is not None
    assert keyword_match("最高法发布新规", ["最高法", "司法"])
    assert is_today_in_site_timezone(published, now)
