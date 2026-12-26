"""数据同步编排：provider → store（原始价 + 本地复权）。"""
from __future__ import annotations

import pandas as pd

from stocksystem.config import Config
from stocksystem.data import code as code_utils
from stocksystem.data.adjustment import compute_adjust_factors
from stocksystem.data.providers.base import BaseFetcher, DataFetcherManager
from stocksystem.data.store import DuckDBStore
from stocksystem.logging import get_logger

log = get_logger("stocksystem.data.sync")


def build_manager(cfg: Config) -> DataFetcherManager:
    """按配置构建数据源管理器（主源 + 可选免费兜底）。"""
    from stocksystem.data.providers.financial_api import FinancialApiFetcher

    fetchers: list[BaseFetcher] = [FinancialApiFetcher()]
    if cfg.enable_free_fallback:
        try:
            from stocksystem.data.providers.akshare_provider import AkshareFetcher

            fetchers.append(AkshareFetcher())
        except ImportError:
            log.warning("akshare 未安装，免费源兜底关闭")
    return DataFetcherManager(fetchers)


def sync_daily(
    cfg: Config,
    store: DuckDBStore,
    thscode: str,
    start: str,
    end: str | None = None,
) -> None:
    """同步单标的日线到本地库：拉取原始价 + 复权事件 + 本地算复权因子。"""
    thscode = code_utils.normalize_thscode(thscode)
    end = end or pd.Timestamp.today().strftime("%Y-%m-%d")
    manager = build_manager(cfg)

    # 1. 原始（不复权）日线
    raw = manager.get_daily(thscode, start, end, adjust="none")
    if raw is None or raw.empty:
        log.warning("无数据: %s (%s ~ %s)", thscode, start, end)
        return
    store.upsert_daily(thscode, raw)

    # 2. 复权事件 + 本地算因子
    events = manager.get_adjustment_factors(thscode)
    store.upsert_adjustment_events(thscode, events)
    factors = compute_adjust_factors(raw, events)
    store.write_adjust_factors(thscode, factors)

    # 3. 标的元数据
    store.upsert_symbol(thscode, ticker=code_utils.ticker(thscode))
    log.info("同步完成 %s: %d 行, %d 复权事件", thscode, len(raw), len(events))
