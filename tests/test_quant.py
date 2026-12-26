"""L3 量化层单元测试。"""
from __future__ import annotations

import numpy as np
import pandas as pd

from stocksystem.quant.backtest import ma_cross_signal, run_backtest
from stocksystem.quant.metrics import evaluate


def test_metrics_uptrend():
    equity = pd.Series([100.0, 110.0, 121.0, 133.1])
    m = evaluate(equity, None)
    assert abs(m["cumulative_return"] - 0.331) < 1e-6
    assert m["max_drawdown"] == 0.0
    assert m["annualized_return"] > 0


def test_max_drawdown():
    equity = pd.Series([100.0, 120.0, 90.0, 110.0])
    m = evaluate(equity, None)
    # 峰值 120 → 90，回撤 = (90-120)/120 = -0.25
    assert abs(m["max_drawdown"] - (-0.25)) < 1e-9


def test_backtest_buy_signal():
    df = pd.DataFrame(
        {
            "date": pd.date_range("2024-01-01", periods=5),
            "open": [10.0, 10.0, 11.0, 12.0, 13.0],
            "high": [10.5, 11.0, 12.0, 13.0, 14.0],
            "low": [9.5, 9.5, 10.0, 11.0, 12.0],
            "close": [10.0, 11.0, 12.0, 13.0, 14.0],
            "volume": [1000] * 5,
        }
    )
    signal = pd.Series([1, 0, 0, 0, 0])
    result = run_backtest(df, signal, initial_cash=100000)
    assert len(result.trades) == 1
    t = result.trades.iloc[0]
    assert t["action"] == "buy"
    assert t["qty"] >= 100
    assert t["price"] == 10.0  # 次日开盘成交


def test_ma_cross_signal_generates():
    rng = np.random.default_rng(1)
    close = pd.Series(10 + np.cumsum(rng.normal(0, 0.2, 100)))
    sig = ma_cross_signal(pd.DataFrame({"close": close}))
    assert set(sig.unique()).issubset({-1, 0, 1})
    assert (sig != 0).sum() > 0
