"""技术指标计算（纯 pandas/numpy，无 TA-Lib 依赖）。

对齐知识手册第 4 章口径。参考 abu IndicatorBu「彻底不用 talib」的思路，
避免 TA-Lib C 库安装门槛；指标公式为国内通用口径，可与同花顺/通达信大致对齐。
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def ma(close: pd.Series, n: int) -> pd.Series:
    return close.rolling(n).mean()


def ema(close: pd.Series, n: int) -> pd.Series:
    return close.ewm(span=n, adjust=False).mean()


def macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9):
    """返回 (DIF, DEA, MACD柱)。"""
    dif = ema(close, fast) - ema(close, slow)
    dea = ema(dif, signal)
    hist = 2 * (dif - dea)
    return dif, dea, hist


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    """Wilder's RSI。"""
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / n, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / n, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - 100 / (1 + rs)


def kdj(high: pd.Series, low: pd.Series, close: pd.Series, n: int = 9, m1: int = 3, m2: int = 3):
    """返回 (K, D, J)。RSV 周期 n，K/D 用 SMA(m,1) 平滑，J = 3K - 2D。"""
    lowest = low.rolling(n).min()
    highest = high.rolling(n).max()
    rsv = (close - lowest) / (highest - lowest).replace(0, np.nan) * 100
    k = rsv.ewm(alpha=1 / m1, adjust=False).mean()
    d = k.ewm(alpha=1 / m2, adjust=False).mean()
    j = 3 * k - 2 * d
    return k, d, j


def boll(close: pd.Series, n: int = 20, k: float = 2.0):
    """返回 (上轨, 中轨, 下轨)。"""
    mid = ma(close, n)
    std = close.rolling(n).std()
    return mid + k * std, mid, mid - k * std


def _true_range(high, low, close) -> pd.Series:
    prev_close = close.shift(1)
    return pd.concat(
        [high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1
    ).max(axis=1)


def atr(high: pd.Series, low: pd.Series, close: pd.Series, n: int = 14) -> pd.Series:
    """Wilder's ATR。"""
    return _true_range(high, low, close).ewm(alpha=1 / n, adjust=False).mean()


def obv(close: pd.Series, volume: pd.Series) -> pd.Series:
    direction = np.sign(close.diff()).fillna(0)
    return (direction * volume).cumsum()


def bias(close: pd.Series, n: int = 6) -> pd.Series:
    return (close - ma(close, n)) / ma(close, n) * 100


def wr(high: pd.Series, low: pd.Series, close: pd.Series, n: int = 14) -> pd.Series:
    highest = high.rolling(n).max()
    lowest = low.rolling(n).min()
    return (highest - close) / (highest - lowest).replace(0, np.nan) * 100


def dmi(high, low, close, n: int = 14):
    """返回 (+DI, -DI, ADX)。Wilder's 口径。"""
    up = high.diff()
    down = -low.diff()
    plus_dm = pd.Series(np.where((up > down) & (up > 0), up, 0.0), index=high.index)
    minus_dm = pd.Series(np.where((down > up) & (down > 0), down, 0.0), index=high.index)
    atr_n = atr(high, low, close, n)
    plus_di = 100 * plus_dm.ewm(alpha=1 / n, adjust=False).mean() / atr_n
    minus_di = 100 * minus_dm.ewm(alpha=1 / n, adjust=False).mean() / atr_n
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    adx = dx.ewm(alpha=1 / n, adjust=False).mean()
    return plus_di, minus_di, adx


def compute_all(df: pd.DataFrame) -> pd.DataFrame:
    """计算全部核心指标，返回原 DataFrame 追加指标列。

    输入需含 open/high/low/close/volume（amount 可选）。
    """
    out = df.copy()
    close, high, low, volume = out["close"], out["high"], out["low"], out["volume"]

    for n in (5, 10, 20, 60):
        out[f"ma{n}"] = ma(close, n)

    dif, dea, hist = macd(close)
    out["macd_dif"], out["macd_dea"], out["macd_hist"] = dif, dea, hist

    k, d, j = kdj(high, low, close)
    out["kdj_k"], out["kdj_d"], out["kdj_j"] = k, d, j

    for n in (6, 12, 24):
        out[f"rsi{n}"] = rsi(close, n)

    out["boll_upper"], out["boll_mid"], out["boll_lower"] = boll(close)
    out["atr14"] = atr(high, low, close, 14)
    out["obv"] = obv(close, volume)
    out["bias6"] = bias(close, 6)
    out["wr14"] = wr(high, low, close, 14)
    out["dmi_pdi"], out["dmi_mdi"], out["dmi_adx"] = dmi(high, low, close, 14)

    return out
