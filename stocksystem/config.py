"""全局配置：从环境变量 / .env 加载，集中解析。

参考 daily_stock_analysis 的 Config 单例思想，但保持极简——只保留当前需要的字段。
"""
from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass
class Config:
    """Stock-System 全局配置。"""

    # 数据源（同花顺 Financial-API 主源）
    hithink_api_key: str = ""
    hithink_base_url: str = "https://fuyao.aicubes.cn"
    # 免费源兜底
    enable_free_fallback: bool = True
    # 存储
    db_path: str = "data/market.duckdb"
    data_root: str = "data"
    max_lag_trading_days: int = 7
    # LLM（预留）
    deepseek_api_key: str = ""
    llm_model: str = "deepseek-chat"

    @classmethod
    def load(cls, env_file: str | None = None) -> "Config":
        load_dotenv(env_file, override=False)
        c = cls()
        c.hithink_api_key = os.getenv("HITHINK_FINANCE_API_KEY", "")
        c.hithink_base_url = os.getenv(
            "HITHINK_FINANCE_BASE_URL", "https://fuyao.aicubes.cn"
        )
        c.enable_free_fallback = _bool(os.getenv("ENABLE_FREE_FALLBACK", "1"))
        c.db_path = os.getenv("MARKETDB_DB_PATH", "data/market.duckdb")
        c.data_root = os.getenv("DATA_ROOT", "data")
        c.max_lag_trading_days = _int(os.getenv("MAX_LAG_TRADING_DAYS", "7"), 7)
        c.deepseek_api_key = os.getenv("DEEPSEEK_API_KEY", "")
        c.llm_model = os.getenv("LLM_MODEL", "deepseek-chat")
        return c


def _bool(v: str) -> bool:
    return v.strip().lower() in {"1", "true", "yes", "on"}


def _int(v: str, default: int) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


_config: Config | None = None


def get_config() -> Config:
    """返回全局配置单例（首次调用时加载）。"""
    global _config
    if _config is None:
        _config = Config.load()
    return _config
