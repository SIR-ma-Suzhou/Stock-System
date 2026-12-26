"""L1 数据层单元测试。"""
from __future__ import annotations

import pandas as pd
import pytest

from stocksystem.data import code as c
from stocksystem.data.adjustment import compute_adjust_factors
from stocksystem.data.store import DuckDBStore


def test_normalize_thscode():
    assert c.normalize_thscode("600519") == "600519.SH"
    assert c.normalize_thscode("000001") == "000001.SZ"
    assert c.normalize_thscode("430047") == "430047.BJ"
    assert c.normalize_thscode("688981.SH") == "688981.SH"
    assert c.ticker("600519.SH") == "600519"
    assert c.is_a_stock("600519.SH")
    assert not c.is_a_stock("430047.BJ")


def test_adjust_factors_cash_dividend():
    daily = pd.DataFrame(
        {"date": pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03"]), "close": [10.0, 10.0, 10.0]}
    )
    events = pd.DataFrame(
        {"ex_date": pd.to_datetime(["2024-01-03"]), "cash_div": [1.0], "share_div": [0.0]}
    )
    f = compute_adjust_factors(daily, events)
    assert f["forward_factor"].tolist() == pytest.approx([0.9, 0.9, 1.0])
    assert f["backward_factor"].tolist() == pytest.approx([1.0, 1.0, 10 / 9])


def test_store_roundtrip_and_views(tmp_path):
    store = DuckDBStore(str(tmp_path / "test.duckdb"))
    store.ensure_schema()
    daily = pd.DataFrame(
        {
            "date": pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03"]),
            "open": [10, 10, 10],
            "high": [10, 10, 10],
            "low": [10, 10, 10],
            "close": [10, 10, 10],
            "volume": [100, 100, 100],
            "amount": [1000, 1000, 1000],
        }
    )
    events = pd.DataFrame(
        {"ex_date": pd.to_datetime(["2024-01-03"]), "cash_div": [1.0], "share_div": [0.0]}
    )
    store.upsert_daily("600519.SH", daily)
    store.upsert_adjustment_events("600519.SH", events)
    store.write_adjust_factors("600519.SH", compute_adjust_factors(daily, events))

    raw = store.get_daily("600519.SH", "none")
    qfq = store.get_daily("600519.SH", "qfq")
    hfq = store.get_daily("600519.SH", "hfq")
    assert raw["close"].tolist() == pytest.approx([10.0, 10.0, 10.0])
    assert qfq["close"].tolist() == pytest.approx([9.0, 9.0, 10.0])
    assert hfq["close"].tolist() == pytest.approx([10.0, 10.0, 10 * 10 / 9])
    store.close()
