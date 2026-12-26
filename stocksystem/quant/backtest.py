"""回测引擎：信号 → 订单 → 资金曲线 + 绩效，含 A 股约束。

约束（对齐知识手册第 7 章、参考 abu TradeBu）：
- T+1：信号基于当日收盘计算，次日开盘成交
- 涨跌停不可成交（近似：开盘价 ≥ 昨收×1.099 视为涨停买不进，≤ 昨收×0.901 跌停卖不出）
- 100 股整数倍
- 费用：佣金万2.5（最低 5 元）+ 卖出印花税 0.05% + 滑点
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from stocksystem.quant.metrics import evaluate


@dataclass
class BacktestResult:
    trades: pd.DataFrame
    equity: pd.Series
    metrics: dict


def run_backtest(
    df: pd.DataFrame,
    signal: pd.Series,
    initial_cash: float = 1_000_000.0,
    commission_rate: float = 0.00025,
    min_commission: float = 5.0,
    stamp_tax: float = 0.0005,
    slippage: float = 0.0,
    lot_size: int = 100,
) -> BacktestResult:
    """执行单标的、单仓位的简单回测。

    参数 df 需含 date/open/high/low/close（按日期升序）；signal 与 df 同索引，
    取 1=买入、-1=卖出、0=持有。
    """
    cash = initial_cash
    shares = 0
    position_cost = 0.0  # 持仓总成本（含买入费用）
    trades: list[dict] = []
    equity_vals = [initial_cash]

    for t in range(len(df) - 1):
        sig = int(signal.iloc[t])
        exec_date = df["date"].iloc[t + 1]
        open_px = float(df["open"].iloc[t + 1])
        prev_close = float(df["close"].iloc[t])

        limit_up = open_px >= prev_close * 1.099
        limit_down = open_px <= prev_close * 0.901

        if sig == 1 and shares == 0 and not limit_up:
            price = open_px * (1 + slippage)
            qty = int(cash / (price * lot_size * (1 + commission_rate))) * lot_size
            if qty >= lot_size:
                cost = qty * price
                fee = max(cost * commission_rate, min_commission)
                cash -= cost + fee
                shares = qty
                position_cost = cost + fee
                trades.append(
                    {"date": exec_date, "action": "buy", "price": price, "qty": qty, "fee": fee, "pnl": np.nan}
                )
        elif sig == -1 and shares > 0 and not limit_down:
            price = open_px * (1 - slippage)
            proceeds = shares * price
            fee = max(proceeds * commission_rate, min_commission) + proceeds * stamp_tax
            cash += proceeds - fee
            pnl = (proceeds - fee) - position_cost
            trades.append(
                {"date": exec_date, "action": "sell", "price": price, "qty": shares, "fee": fee, "pnl": pnl}
            )
            shares = 0
            position_cost = 0.0

        equity_vals.append(cash + shares * float(df["close"].iloc[t + 1]))

    equity = pd.Series(equity_vals, index=df["date"].iloc[: len(equity_vals)])
    trades_df = pd.DataFrame(trades)
    metrics = evaluate(equity, trades_df if not trades_df.empty else None)
    return BacktestResult(trades=trades_df, equity=equity, metrics=metrics)


def ma_cross_signal(df: pd.DataFrame, fast: int = 5, slow: int = 20) -> pd.Series:
    """双均线信号：fast 上穿 slow 买入(1)，下穿卖出(-1)，其余持有(0)。"""
    fast_ma = df["close"].rolling(fast).mean()
    slow_ma = df["close"].rolling(slow).mean()
    cross_up = (fast_ma > slow_ma) & (fast_ma.shift(1) <= slow_ma.shift(1))
    cross_down = (fast_ma < slow_ma) & (fast_ma.shift(1) >= slow_ma.shift(1))
    signal = pd.Series(0, index=df.index, dtype=int)
    signal[cross_up] = 1
    signal[cross_down] = -1
    return signal
