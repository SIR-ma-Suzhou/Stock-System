"""筹码分布（CYQ）三角形算法，对齐知识手册第 4 章 4.4.7。

参考 stock-master core/kline/cyq.py 的 CYQCalculator：
以 N 个交易日、M 档价格精度，用「换手率衰减 + 三角形分布」模拟筹码堆积。

注意：完整 CYQ 需要「换手率」数据（= 成交量 / 流通股本）。当前 L1 数据层尚未落
流通股本，调用方需在输入 DataFrame 中提供 `turnover_rate`（百分比，如 3.0 表示 3%）。
"""
from __future__ import annotations

import numpy as np
import pandas as pd


class CyqCalculator:
    def __init__(self, accuracy_factor: int = 150, cyq_days: int = 210) -> None:
        self.accuracy_factor = accuracy_factor
        self.cyq_days = cyq_days

    def calc(self, df: pd.DataFrame) -> dict:
        """输入含 open/high/low/close/volume/turnover_rate 的日线，返回筹码分布指标。

        返回 dict：profit_ratio(获利比例%)、avg_cost(平均成本)、
        cost_90_low/high、cost_70_low/high、concentration(集中度)。
        """
        if "turnover_rate" not in df.columns:
            raise ValueError("CYQ 需要 turnover_rate（换手率）列，L1 尚未落库流通股本")

        data = df.tail(self.cyq_days).reset_index(drop=True)
        if data.empty:
            return {}

        max_price = float(data["high"].max())
        min_price = float(data["low"].min())
        accuracy = max(0.01, (max_price - min_price) / (self.accuracy_factor - 1))
        yrange = np.array([min_price + i * accuracy for i in range(self.accuracy_factor)])

        chips = np.zeros(self.accuracy_factor)
        for _, row in data.iterrows():
            o, c, h, l = (float(row[k]) for k in ("open", "close", "high", "low"))
            turnover = min(1.0, float(row["turnover_rate"]) / 100.0)
            avg = (o + c + h + l) / 4.0

            # 换手率衰减：既有筹码按 (1 - turnover) 保留
            chips = chips * (1.0 - turnover)

            # 当日新增筹码按三角形分布叠加
            price_range = h - l
            if price_range <= 0 or h == l:  # 一字板
                idx = self._nearest_index(avg, yrange)
                chips[idx] += turnover
                continue
            for i, p in enumerate(yrange):
                if p < l or p > h:
                    continue
                if p <= avg:
                    weight = (p - l) / (avg - l) if avg > l else 1.0
                else:
                    weight = (h - p) / (h - avg) if h > avg else 1.0
                chips[i] += turnover * max(0.0, weight)

        total = chips.sum()
        if total <= 0:
            return {}

        dist = chips / total  # 归一化为概率分布
        close_last = float(data["close"].iloc[-1])
        profit_ratio = float(dist[yrange <= close_last].sum() * 100)

        # 平均成本（50% 分位）
        cum = np.cumsum(dist)
        avg_cost = float(yrange[np.searchsorted(cum, 0.5)])

        cost_90_low, cost_90_high = self._cost_band(yrange, cum, 0.05, 0.95)
        cost_70_low, cost_70_high = self._cost_band(yrange, cum, 0.15, 0.85)

        concentration = (
            (cost_90_high - cost_90_low) / (cost_90_high + cost_90_low)
            if (cost_90_high + cost_90_low) > 0
            else 0.0
        )

        return {
            "profit_ratio": round(profit_ratio, 2),
            "avg_cost": round(avg_cost, 2),
            "cost_90_low": round(cost_90_low, 2),
            "cost_90_high": round(cost_90_high, 2),
            "cost_70_low": round(cost_70_low, 2),
            "cost_70_high": round(cost_70_high, 2),
            "concentration": round(concentration, 4),
        }

    @staticmethod
    def _nearest_index(price: float, yrange: np.ndarray) -> int:
        return int(np.abs(yrange - price).argmin())

    @staticmethod
    def _cost_band(yrange, cum, low_q, high_q):
        low = float(yrange[np.searchsorted(cum, low_q)])
        high = float(yrange[np.searchsorted(cum, high_q)])
        return low, high
