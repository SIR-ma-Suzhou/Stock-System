"""L2 指标/选股层单元测试。"""
from __future__ import annotations

import numpy as np
import pandas as pd

from stocksystem.indicators.cyq import CyqCalculator
from stocksystem.indicators.technical import compute_all, ma, macd
from stocksystem.screening.strategies import screen


def _make_df(n: int = 100) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    close = pd.Series(10 + np.cumsum(rng.normal(0, 0.1, n)))
    return pd.DataFrame(
        {
            "date": pd.date_range("2024-01-01", periods=n),
            "open": close.shift(1).fillna(close.iloc[0]),
            "high": close + 0.2,
            "low": close - 0.2,
            "close": close,
            "volume": pd.Series(rng.integers(1000, 2000, n)),
            "amount": pd.Series(rng.integers(1e7, 2e7, n)),
        }
    )


def test_ma_macd_basic():
    df = _make_df()
    assert len(ma(df["close"], 5).dropna()) == len(df) - 4
    dif, dea, hist = macd(df["close"])
    assert dif.notna().sum() > 0


def test_compute_all_columns():
    df = compute_all(_make_df(200))
    for col in [
        "ma5", "ma20", "ma60", "macd_dif", "kdj_k", "rsi6", "rsi24",
        "atr14", "boll_upper", "boll_lower", "obv", "bias6", "dmi_adx",
    ]:
        assert col in df.columns
        assert df[col].notna().sum() > 0


def test_rsi_range():
    df = compute_all(_make_df(200))
    r = df["rsi24"].dropna()
    assert r.between(-0.001, 100.001).all()


def test_cyq():
    df = _make_df(220)
    df["turnover_rate"] = 2.0  # 2% 换手率
    result = CyqCalculator().calc(df)
    assert "profit_ratio" in result
    assert 0 <= result["profit_ratio"] <= 100
    assert result["avg_cost"] > 0


def test_screen_ma_bull_uptrend():
    df = _make_df(200)
    # 构造线性上涨趋势，使均线多头排列
    close = pd.Series(np.linspace(10, 20, len(df)))
    df["close"] = close
    df["open"] = close.shift(1).fillna(close.iloc[0])
    df["high"] = close + 0.2
    df["low"] = close - 0.2
    ind = compute_all(df)
    results = screen(ind)
    assert results["ma_bull"] is True
