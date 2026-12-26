"""选股策略：统一 check 接口 + 注册表。

参考 stock-master 的「一个策略一个函数 + 元数据注册」设计：
每个策略接收「已含指标列」的日线 DataFrame，返回是否触发（最新一根 K 线）。
新增策略只需写函数并在 STRATEGIES 注册，零侵入。
"""
from __future__ import annotations

from typing import Callable

import pandas as pd

Strategy = Callable[[pd.DataFrame], bool]


def _enter_volume(df: pd.DataFrame) -> bool:
    """放量上涨：涨>2% 且收>开，成交额≥2亿，量/5日均量≥2。"""
    if len(df) < 6 or "amount" not in df.columns:
        return False
    last = df.iloc[-1]
    prev_close = df["close"].iloc[-2]
    vol_ma5 = df["volume"].iloc[-6:-1].mean()
    return (
        last["close"] > last["open"]
        and (last["close"] / prev_close - 1) > 0.02
        and last["amount"] >= 2e8
        and vol_ma5 > 0
        and last["volume"] / vol_ma5 >= 2
    )


def _ma_bull(df: pd.DataFrame) -> bool:
    """均线多头：MA5 > MA10 > MA20 且收盘站上 MA5。"""
    if len(df) < 20 or "ma5" not in df.columns:
        return False
    last = df.iloc[-1]
    return bool(
        last["ma5"] > last["ma10"] > last["ma20"] and last["close"] > last["ma5"]
    )


def _breakthrough_platform(df: pd.DataFrame) -> bool:
    """突破平台：昨收≤MA60、今收>MA60，且放量（量>5日均量×1.5）。"""
    if len(df) < 61 or "ma60" not in df.columns:
        return False
    last, prev = df.iloc[-1], df.iloc[-2]
    vol_ma5 = df["volume"].iloc[-6:-1].mean()
    return bool(
        prev["close"] <= prev["ma60"]
        and last["close"] > last["ma60"]
        and vol_ma5 > 0
        and last["volume"] > vol_ma5 * 1.5
    )


def _turtle(df: pd.DataFrame) -> bool:
    """海龟交易：收盘价 ≥ 近 60 日最高收盘价。"""
    if len(df) < 60:
        return False
    return bool(df["close"].iloc[-1] >= df["close"].iloc[-60:].max())


def _low_atr(df: pd.DataFrame) -> bool:
    """低 ATR 成长：ATR14 相对股价低于 2%（低波动）。"""
    if len(df) < 20 or "atr14" not in df.columns:
        return False
    return bool(df["atr14"].iloc[-1] / df["close"].iloc[-1] < 0.02)


STRATEGIES: dict[str, tuple[str, Strategy]] = {
    "volume_up": ("放量上涨", _enter_volume),
    "ma_bull": ("均线多头", _ma_bull),
    "breakthrough": ("突破平台", _breakthrough_platform),
    "turtle": ("海龟交易", _turtle),
    "low_atr": ("低ATR成长", _low_atr),
}


def screen(df: pd.DataFrame, name: str | None = None) -> dict[str, bool]:
    """对一只股票跑策略，返回 {策略key: 是否触发}。name 指定时只跑该策略。"""
    targets = {name: STRATEGIES[name]} if name else STRATEGIES
    return {key: fn(df) for key, (_, fn) in targets.items()}
