"""L4 执行层单元测试。"""
from __future__ import annotations

from stocksystem.execution.broker import SimBroker
from stocksystem.execution.risk import validate_order


def test_simbroker_buy_sell_roundtrip():
    b = SimBroker(initial_cash=100000)
    order = b.place_order("600519.SH", "buy", 10.0, 1000)
    assert order.status == "filled"
    assert b.get_position()[0]["qty"] == 1000
    assert b.get_balance()["cash"] < 100000  # 扣了费用

    sell = b.place_order("600519.SH", "sell", 11.0, 1000)
    assert sell.status == "filled"
    assert b.get_position() == []
    assert b.get_balance()["cash"] > 100000  # 盈利


def test_simbroker_reject_insufficient():
    b = SimBroker(initial_cash=1000)
    order = b.place_order("600519.SH", "buy", 10.0, 10000)
    assert order.status == "rejected"


def test_validate_order():
    b = SimBroker(initial_cash=100000)
    assert validate_order(b, "600519.SH", "buy", 10.0, 100) == []
    assert "multiple of 100" in validate_order(b, "600519.SH", "buy", 10.0, 150)[0]
    assert validate_order(b, "600519.SH", "sell", 10.0, 100) == ["insufficient position"]
    assert validate_order(b, "600519.SH", "buy", 100000.0, 100) == ["insufficient cash"]
