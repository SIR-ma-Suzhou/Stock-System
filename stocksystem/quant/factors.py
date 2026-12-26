"""因子库：动量、波动、均线乖离等基础因子，对齐知识手册第 5 章 5.2。"""
from __future__ import annotations

import pandas as pd


def momentum(close: pd.Series, n: int) -> pd.Series:
    """N 日动量：close / close.shift(n) - 1。"""
    return close / close.shift(n) - 1


def volatility(close: pd.Series, n: int) -> pd.Series:
    """N 日收益波动率（标准差）。"""
    return close.pct_change().rolling(n).std()


def ma_bias(close: pd.Series, n: int) -> pd.Series:
    """N 日均线乖离率。"""
    return close / close.rolling(n).mean() - 1
