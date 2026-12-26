"""LLM 客户端（OpenAI 兼容接口，默认 DeepSeek）。

参考 daily_stock_analysis 的 LLM 抽象思想，但保持极简——只做一个
OpenAI 兼容的 chat 客户端，base_url/model 可配，便于切换 DeepSeek/OpenAI/中转站。
"""
from __future__ import annotations

import os

import requests

from stocksystem.config import get_config


class LLMClient:
    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
    ) -> None:
        cfg = get_config()
        self.api_key = api_key or cfg.deepseek_api_key or os.getenv("LLM_API_KEY", "")
        self.base_url = (
            base_url or os.getenv("LLM_BASE_URL", "https://api.deepseek.com")
        ).rstrip("/")
        self.model = model or cfg.llm_model

    def chat(self, messages: list[dict], temperature: float = 0.7) -> str:
        """发送 messages，返回助手文本回复。"""
        if not self.api_key:
            raise RuntimeError("未配置 DEEPSEEK_API_KEY / LLM_API_KEY")
        resp = requests.post(
            f"{self.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={"model": self.model, "messages": messages, "temperature": temperature},
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]
