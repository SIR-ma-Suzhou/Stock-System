"""下单前风控校验，对齐知识手册第 6 章 6.5。"""
from __future__ import annotations

from stocksystem.execution.broker import BaseBroker


def validate_order(
    broker: BaseBroker, symbol: str, side: str, price: float, qty: int
) -> list[str]:
    """返回错误列表；空列表表示通过。"""
    errors: list[str] = []
    if price <= 0:
        errors.append("price must be > 0")
    if qty <= 0 or qty % 100 != 0:
        errors.append("qty must be a positive multiple of 100")
    if side not in ("buy", "sell"):
        errors.append("side must be 'buy' or 'sell'")
        return errors
    if side == "buy":
        if price * qty > broker.get_balance()["cash"]:
            errors.append("insufficient cash")
    elif side == "sell":
        positions = {p["symbol"]: p for p in broker.get_position()}
        if symbol not in positions or positions[symbol]["qty"] < qty:
            errors.append("insufficient position")
    return errors
