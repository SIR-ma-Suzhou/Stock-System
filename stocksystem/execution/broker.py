"""交易执行：BaseBroker 抽象 + 模拟盘 SimBroker。

参考 easytrader 的统一 Trader 抽象（balance/position/buy/sell 同一组接口），
miniqmt/GUI 通道后续按此抽象接入，当前先落地内存模拟盘。
"""
from __future__ import annotations

import abc
from dataclasses import dataclass, field


@dataclass
class Order:
    order_id: int
    symbol: str
    side: str  # buy / sell
    price: float
    qty: int
    status: str = "filled"  # 模拟盘立即成交


class BaseBroker(abc.ABC):
    @abc.abstractmethod
    def get_balance(self) -> dict: ...

    @abc.abstractmethod
    def get_position(self) -> list[dict]: ...

    @abc.abstractmethod
    def place_order(self, symbol: str, side: str, price: float, qty: int) -> Order: ...

    @abc.abstractmethod
    def cancel_order(self, order_id: int) -> bool: ...


class SimBroker(BaseBroker):
    """内存模拟盘：维护现金与持仓，立即成交，费用同回测口径（佣金万2.5/印花税0.05%）。"""

    def __init__(
        self,
        initial_cash: float = 1_000_000.0,
        commission_rate: float = 0.00025,
        stamp_tax: float = 0.0005,
    ) -> None:
        self.cash = initial_cash
        self.positions: dict[str, dict] = {}
        self.orders: list[Order] = []
        self._next_id = 1
        self.commission_rate = commission_rate
        self.stamp_tax = stamp_tax

    def get_balance(self) -> dict:
        market_value = sum(p["qty"] * p["price"] for p in self.positions.values())
        return {
            "cash": round(self.cash, 2),
            "market_value": round(market_value, 2),
            "total": round(self.cash + market_value, 2),
        }

    def get_position(self) -> list[dict]:
        return [{"symbol": k, **v} for k, v in self.positions.items()]

    def place_order(self, symbol: str, side: str, price: float, qty: int) -> Order:
        order = Order(order_id=self._next_id, symbol=symbol, side=side, price=price, qty=qty)
        self._next_id += 1

        if side == "buy":
            cost = qty * price
            fee = max(cost * self.commission_rate, 5)
            if cost + fee > self.cash:
                order.status = "rejected"
            else:
                self.cash -= cost + fee
                pos = self.positions.get(symbol, {"qty": 0, "price": 0.0})
                new_qty = pos["qty"] + qty
                pos["price"] = (pos["price"] * pos["qty"] + cost) / new_qty
                pos["qty"] = new_qty
                self.positions[symbol] = pos
        elif side == "sell":
            pos = self.positions.get(symbol)
            if not pos or pos["qty"] < qty:
                order.status = "rejected"
            else:
                proceeds = qty * price
                fee = max(proceeds * self.commission_rate, 5) + proceeds * self.stamp_tax
                self.cash += proceeds - fee
                pos["qty"] -= qty
                if pos["qty"] == 0:
                    del self.positions[symbol]

        self.orders.append(order)
        return order

    def cancel_order(self, order_id: int) -> bool:
        # 模拟盘立即成交，不支持撤单
        return False
