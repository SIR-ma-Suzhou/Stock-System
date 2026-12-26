"""数据源抽象：BaseFetcher + 熔断器 + 多源 failover 管理。

参考 daily_stock_analysis 的 DataFetcherManager + CircuitBreaker 设计。
"""
from __future__ import annotations

import abc
import time
from dataclasses import dataclass

import pandas as pd


@dataclass
class CircuitBreaker:
    """简单熔断器：连续失败达到阈值后冷却一段时间。"""

    failure_threshold: int = 3
    cooldown_seconds: int = 300
    _failures: int = 0
    _open_until: float = 0.0

    @property
    def is_open(self) -> bool:
        return time.time() < self._open_until

    def record_success(self) -> None:
        self._failures = 0

    def record_failure(self) -> None:
        self._failures += 1
        if self._failures >= self.failure_threshold:
            self._open_until = time.time() + self.cooldown_seconds
            self._failures = 0


class BaseFetcher(abc.ABC):
    """数据源基类。子类实现 get_daily；get_adjustment_factors 默认空。"""

    name: str = "base"
    priority: int = 100  # 数值越小优先级越高

    def __init__(self) -> None:
        self.breaker = CircuitBreaker()

    @abc.abstractmethod
    def get_daily(
        self, thscode: str, start: str, end: str, adjust: str = "qfq"
    ) -> pd.DataFrame:
        """返回标准化日线，列：date/open/high/low/close/volume/amount。"""

    def get_adjustment_factors(self, thscode: str) -> pd.DataFrame:
        """返回复权事件，列：ex_date/cash_div/share_div；无数据返回空 DataFrame。"""
        return pd.DataFrame(columns=["ex_date", "cash_div", "share_div"])


class DataFetcherManager:
    """按优先级对多个数据源做 failover + 熔断。"""

    def __init__(self, fetchers: list[BaseFetcher]) -> None:
        self.fetchers = sorted(fetchers, key=lambda f: f.priority)

    def get_daily(
        self, thscode: str, start: str, end: str, adjust: str = "qfq"
    ) -> pd.DataFrame:
        last_err: Exception | None = None
        for fetcher in self.fetchers:
            if fetcher.breaker.is_open:
                continue
            try:
                df = fetcher.get_daily(thscode, start, end, adjust)
                fetcher.breaker.record_success()
                return df
            except Exception as e:  # noqa: BLE001
                last_err = e
                fetcher.breaker.record_failure()
        raise RuntimeError(f"所有数据源均失败: {last_err}")

    def get_adjustment_factors(self, thscode: str) -> pd.DataFrame:
        for fetcher in self.fetchers:
            try:
                df = fetcher.get_adjustment_factors(thscode)
                if not df.empty:
                    return df
            except Exception:
                continue
        return pd.DataFrame(columns=["ex_date", "cash_div", "share_div"])
