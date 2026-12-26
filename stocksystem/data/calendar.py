"""A 股交易日历：优先 akshare，失败回退工作日（不含节假日，仅兜底）。"""
from __future__ import annotations

import pandas as pd

_cache: pd.DatetimeIndex | None = None


def get_trade_dates(
    start: str | None = None, end: str | None = None
) -> pd.DatetimeIndex:
    """返回 A 股交易日（DatetimeIndex，已归一化到日期）。"""
    global _cache
    if _cache is None:
        _cache = _load_trade_dates()
    idx = _cache
    if start:
        idx = idx[idx >= pd.Timestamp(start)]
    if end:
        idx = idx[idx <= pd.Timestamp(end)]
    return idx


def _load_trade_dates() -> pd.DatetimeIndex:
    try:
        import akshare as ak

        df = ak.tool_trade_date_hist_sina()
        dates = pd.to_datetime(df["trade_date"])
        return pd.DatetimeIndex(sorted(dates)).normalize()
    except Exception:
        # 回退：近 10 年工作日（不含节假日，仅兜底，口径不精确）
        dates = pd.bdate_range("2015-01-01", pd.Timestamp.today())
        return pd.DatetimeIndex(dates).normalize()


def is_trade_date(d: str | pd.Timestamp) -> bool:
    return pd.Timestamp(d).normalize() in get_trade_dates()
