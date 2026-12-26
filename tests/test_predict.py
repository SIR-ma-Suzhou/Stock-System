"""L3 预测层单元测试。"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from stocksystem.predict.analyzer import analyze, build_context, parse_dashboard


def _make_df(n: int = 120) -> pd.DataFrame:
    rng = np.random.default_rng(7)
    close = pd.Series(10 + np.cumsum(rng.normal(0, 0.1, n)))
    return pd.DataFrame(
        {
            "date": pd.date_range("2024-01-01", periods=n),
            "open": close.shift(1).fillna(close.iloc[0]),
            "high": close + 0.2,
            "low": close - 0.2,
            "close": close,
            "volume": pd.Series(rng.integers(1000, 2000, n)),
        }
    )


def test_build_context():
    ctx = build_context(_make_df())
    assert "latest_close" in ctx
    assert ctx["latest_close"] is not None
    assert "macd_dif" in ctx


def test_parse_dashboard_valid():
    raw = json.dumps(
        {"score": 75, "trend": "上涨", "signal": "买入", "support": 10, "resistance": 12, "risk": "无", "summary": "看涨"}
    )
    d = parse_dashboard(raw)
    assert d["score"] == 75
    assert d["signal"] == "买入"


def test_parse_dashboard_markdown_wrapped():
    raw = '```json\n{"score": 80, "trend": "震荡", "signal": "观望", "support": 9, "resistance": 11, "risk": "x", "summary": "y"}\n```'
    d = parse_dashboard(raw)
    assert d["score"] == 80


def test_parse_dashboard_missing_field():
    with pytest.raises(ValueError):
        parse_dashboard('{"score": 80}')


def test_analyze_with_mock():
    def fake_generate(messages):
        return '{"score": 70, "trend": "上涨", "signal": "买入", "support": 10, "resistance": 12, "risk": "低", "summary": "ok"}'

    d = analyze(_make_df(), fake_generate)
    assert d["signal"] == "买入"
