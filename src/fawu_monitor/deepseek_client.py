from __future__ import annotations

import json

import httpx

from .models import AiAnalysisResult
from .settings import Settings


class DeepSeekClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client = httpx.AsyncClient(timeout=settings.deepseek_timeout_seconds)

    async def close(self) -> None:
        await self._client.aclose()

    async def analyze_content(
        self,
        site_name: str,
        title: str,
        published_at: str,
        content_keywords: list[str],
        content: str,
    ) -> AiAnalysisResult:
        if not self.settings.deepseek_api_key:
            raise RuntimeError("未配置 DEEPSEEK_API_KEY")

        messages = [
            {
                "role": "system",
                "content": (
                    "你是一个中文资讯筛选助手。"
                    "你必须只返回合法 JSON，不要输出 Markdown。"
                    "JSON 字段固定为 relevance_score、relevance_level、summary、matched_keywords、reasoning_brief。"
                    "relevance_score 为 0-100 的整数。"
                    "relevance_level 只能是 高相关、中相关、低相关、无关。"
                    "summary 控制在 80 个中文字符以内。"
                    "reasoning_brief 控制在 60 个中文字符以内。"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"站点：{site_name}\n"
                    f"标题：{title}\n"
                    f"发布时间：{published_at}\n"
                    f"内容关键词：{', '.join(content_keywords) if content_keywords else '无'}\n"
                    "请判断正文与内容关键词的相关性，并输出 JSON。\n"
                    f"正文内容：\n{content[:12000]}"
                ),
            },
        ]

        payload = {
            "model": self.settings.deepseek_model,
            "messages": messages,
            "response_format": {"type": "json_object"},
            "temperature": 0.2,
            "max_tokens": self.settings.deepseek_max_tokens,
        }

        last_error: Exception | None = None
        for attempt in range(1, 4):
            try:
                response = await self._client.post(
                    f"{self.settings.deepseek_base_url.rstrip('/')}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.settings.deepseek_api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
                response.raise_for_status()
                response_payload = response.json()
                content_text = response_payload["choices"][0]["message"]["content"]
                parsed = json.loads(content_text)
                return AiAnalysisResult(
                    relevance_score=int(parsed.get("relevance_score", 0)),
                    relevance_level=str(parsed.get("relevance_level", "无关")).strip() or "无关",
                    summary=str(parsed.get("summary", "")).strip(),
                    matched_keywords=[str(item).strip() for item in parsed.get("matched_keywords", []) if str(item).strip()],
                    reasoning_brief=str(parsed.get("reasoning_brief", "")).strip(),
                )
            except Exception as exc:
                last_error = exc
                if attempt == 3:
                    break
        raise RuntimeError(f"DeepSeek 分析失败：{last_error}") from last_error
