from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from datetime import datetime

import httpx

from .extraction import truncate_text
from .models import ProcessedItem
from .settings import Settings


class FeishuNotifier:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client = httpx.AsyncClient(timeout=30)

    async def close(self) -> None:
        await self._client.aclose()

    async def push_items(self, items: list[ProcessedItem], run_id: str) -> list[str]:
        if not items:
            return []
        if not self.settings.feishu_webhook_url:
            raise RuntimeError("未配置 FEISHU_WEBHOOK_URL")

        cards = self._build_cards(items)
        message_ids: list[str] = []
        for index, payload in enumerate(cards, start=1):
            request_body = self._with_signature(payload)
            response = await self._client.post(
                self.settings.feishu_webhook_url,
                headers={"Content-Type": "application/json"},
                json=request_body,
            )
            response.raise_for_status()
            response_payload = response.json()
            if int(response_payload.get("code", -1)) != 0:
                raise RuntimeError(f"飞书推送失败：{response_payload}")
            message_ids.append(f"{run_id}-page-{index}")
        return message_ids

    def _build_cards(self, items: list[ProcessedItem]) -> list[dict]:
        pages: list[list[ProcessedItem]] = []
        page_size = 8
        for start in range(0, len(items), page_size):
            pages.append(items[start : start + page_size])

        cards: list[dict] = []
        for index, page_items in enumerate(pages, start=1):
            payload = self._build_card(page_items, index, len(pages))
            while len(json.dumps(payload, ensure_ascii=False).encode("utf-8")) > 19_000 and len(page_items) > 1:
                page_items = page_items[:-1]
                payload = self._build_card(page_items, index, len(pages))
            cards.append(payload)
        return cards

    def _build_card(self, items: list[ProcessedItem], page_index: int, total_pages: int) -> dict:
        current_day = datetime.now().strftime("%Y-%m-%d")
        title_prefix = f"{self.settings.feishu_required_keyword} " if self.settings.feishu_required_keyword else ""
        title = f"{title_prefix}站点监控日报 {current_day}"
        if total_pages > 1:
            title = f"{title} ({page_index}/{total_pages})"

        rows = []
        for item in items:
            rows.append(
                {
                    "site_name": item.site_name,
                    "title": truncate_text(item.title, 50),
                    "published_at": item.published_at.strftime("%Y-%m-%d %H:%M"),
                    "ai_score": f"{item.ai_result.relevance_score} / {item.ai_result.relevance_level}",
                    "summary": truncate_text(item.ai_result.summary, 80),
                    "link": f"[打开链接]({item.url})",
                }
            )

        return {
            "msg_type": "interactive",
            "card": {
                "schema": "2.0",
                "config": {"update_multi": True},
                "header": {
                    "template": "blue",
                    "title": {"tag": "plain_text", "content": title},
                },
                "body": {
                    "direction": "vertical",
                    "padding": "12px 12px 12px 12px",
                    "elements": [
                        {
                            "tag": "markdown",
                            "content": f"本页共 {len(items)} 条命中内容，仅推送“今天发布且标题关键词命中”的帖子。",
                            "text_align": "left",
                        },
                        {
                            "tag": "table",
                            "page_size": len(items),
                            "row_height": "auto",
                            "header_style": {
                                "text_align": "left",
                                "text_size": "normal",
                                "background_style": "none",
                                "text_color": "grey",
                                "bold": True,
                                "lines": 1,
                            },
                            "columns": [
                                {"name": "site_name", "display_name": "站点", "data_type": "text"},
                                {"name": "title", "display_name": "标题", "data_type": "text"},
                                {"name": "published_at", "display_name": "发布时间", "data_type": "text", "width": "150px"},
                                {"name": "ai_score", "display_name": "AI相关性", "data_type": "text", "width": "120px"},
                                {"name": "summary", "display_name": "内容概述", "data_type": "text", "width": "280px"},
                                {"name": "link", "display_name": "链接", "data_type": "lark_md", "width": "100px"},
                            ],
                            "rows": rows,
                        },
                    ],
                },
            },
        }

    def _with_signature(self, payload: dict) -> dict:
        if not self.settings.feishu_sign_secret:
            return payload
        timestamp = str(int(time.time()))
        string_to_sign = f"{timestamp}\n{self.settings.feishu_sign_secret}"
        signature = base64.b64encode(
            hmac.new(string_to_sign.encode("utf-8"), digestmod=hashlib.sha256).digest()
        ).decode("utf-8")
        return {"timestamp": timestamp, "sign": signature, **payload}
