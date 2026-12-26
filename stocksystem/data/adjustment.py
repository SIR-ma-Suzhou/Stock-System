"""复权因子计算（后复权 / 前复权），对齐知识手册第 2 章 2.4。

A 股除权除息公式（本数据源事件含现金分红 d 与送股 s，无配股）：
    ratio = prev_close * (1 + s) / (prev_close - d)
    backward_factor[t] = 事件日 ratio 的累计连乘
    forward_factor[t]  = backward_factor[t] / backward_factor[last]
"""
from __future__ import annotations

import pandas as pd


def compute_adjust_factors(
    daily: pd.DataFrame, events: pd.DataFrame
) -> pd.DataFrame:
    """由日线 + 复权事件计算日频复权因子。

    参数 daily 需含 date/close；events 含 ex_date/cash_div/share_div。
    返回列：date/backward_factor/forward_factor。
    """
    cols = ["date", "backward_factor", "forward_factor"]
    if daily is None or daily.empty:
        return pd.DataFrame(columns=cols)

    daily = daily.sort_values("date").reset_index(drop=True)
    daily["prev_close"] = daily["close"].shift(1)

    ev = events.copy() if events is not None and not events.empty else pd.DataFrame(
        columns=["ex_date", "cash_div", "share_div"]
    )
    if not ev.empty:
        ev = ev.set_index("ex_date")
        daily = daily.merge(
            ev[["cash_div", "share_div"]],
            left_on="date",
            right_index=True,
            how="left",
        )
    else:
        daily["cash_div"] = daily["share_div"] = 0.0

    daily["cash_div"] = daily["cash_div"].fillna(0.0)
    daily["share_div"] = daily["share_div"].fillna(0.0)

    # 事件日的复权比例
    mask = (daily["cash_div"] != 0) | (daily["share_div"] != 0)
    pc = daily.loc[mask, "prev_close"]
    d = daily.loc[mask, "cash_div"]
    s = daily.loc[mask, "share_div"]
    denom = (pc - d).replace(0, pd.NA)
    daily["ratio"] = 1.0
    daily.loc[mask, "ratio"] = (pc * (1 + s) / denom).astype(float)

    daily["backward_factor"] = daily["ratio"].fillna(1.0).cumprod()
    last = float(daily["backward_factor"].iloc[-1]) if len(daily) else 1.0
    daily["forward_factor"] = daily["backward_factor"] / last if last else daily["backward_factor"]

    return daily[cols]
