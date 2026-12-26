"""绩效指标，对齐知识手册第 5 章 5.4。"""
from __future__ import annotations

import numpy as np
import pandas as pd

PERIODS_PER_YEAR = 252  # A 股年交易日数


def cumulative_return(equity: pd.Series) -> float:
    if len(equity) < 2 or equity.iloc[0] == 0:
        return 0.0
    return float(equity.iloc[-1] / equity.iloc[0] - 1)


def annualized_return(equity: pd.Series, periods: int = PERIODS_PER_YEAR) -> float:
    if len(equity) < 2 or equity.iloc[0] <= 0:
        return 0.0
    total = float(equity.iloc[-1] / equity.iloc[0])
    return total ** (periods / (len(equity) - 1)) - 1


def annualized_volatility(returns: pd.Series, periods: int = PERIODS_PER_YEAR) -> float:
    if returns.empty:
        return 0.0
    return float(returns.std() * np.sqrt(periods))


def sharpe_ratio(equity: pd.Series, rf: float = 0.0, periods: int = PERIODS_PER_YEAR) -> float:
    returns = equity.pct_change().dropna()
    vol = annualized_volatility(returns, periods)
    if vol == 0:
        return 0.0
    return (annualized_return(equity, periods) - rf) / vol


def max_drawdown(equity: pd.Series) -> float:
    peak = equity.cummax()
    drawdown = (equity - peak) / peak
    return float(drawdown.min())  # 负数


def calmar_ratio(annual_ret: float, max_dd: float) -> float:
    if max_dd == 0:
        return 0.0
    return annual_ret / abs(max_dd)


def win_rate(trades: pd.DataFrame) -> float:
    closed = trades[trades["pnl"].notna()]
    if closed.empty:
        return 0.0
    return float((closed["pnl"] > 0).mean())


def profit_loss_ratio(trades: pd.DataFrame) -> float:
    closed = trades[trades["pnl"].notna()]
    if closed.empty:
        return 0.0
    wins = closed[closed["pnl"] > 0]["pnl"]
    losses = closed[closed["pnl"] <= 0]["pnl"]
    avg_win = float(wins.mean()) if not wins.empty else 0.0
    avg_loss = float(-losses.mean()) if not losses.empty else 0.0
    if avg_loss == 0:
        return float("inf") if avg_win > 0 else 0.0
    return avg_win / avg_loss


def evaluate(equity: pd.Series, trades: pd.DataFrame | None = None) -> dict:
    """汇总所有核心绩效指标。"""
    annual_ret = annualized_return(equity)
    mdd = max_drawdown(equity)
    metrics: dict = {
        "cumulative_return": cumulative_return(equity),
        "annualized_return": annual_ret,
        "annualized_volatility": annualized_volatility(equity.pct_change().dropna()),
        "sharpe": sharpe_ratio(equity),
        "max_drawdown": mdd,
        "calmar": calmar_ratio(annual_ret, mdd),
    }
    if trades is not None and not trades.empty:
        metrics["num_trades"] = int(trades["pnl"].notna().sum())
        metrics["win_rate"] = win_rate(trades)
        metrics["profit_loss_ratio"] = profit_loss_ratio(trades)
    return metrics
