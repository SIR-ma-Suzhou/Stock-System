"""akshare 免费数据源（兜底）。

注意：akshare 依赖较重（需 `pip install "stocksystem[data]"`），仅作主源失败时的兜底。
复权事件暂不提供（get_adjustment_factors 返回空），因此走本源的 qfq/hfq 视图会退化为不复权。
"""
from __future__ import annotations

import pandas as pd

from stocksystem.data.providers.base import BaseFetcher

_ADJUST_MAP = {"none": "", "qfq": "qfq", "hfq": "hfq"}
_EMPTY_DAILY = ["date", "open", "high", "low", "close", "volume", "amount"]


class AkshareFetcher(BaseFetcher):
    name = "akshare"
    priority = 10

    def get_daily(self, thscode, start, end, adjust="qfq"):
        import akshare as ak  # 惰性导入，未安装时触发 failover

        code = thscode.split(".")[0]
        df = ak.stock_zh_a_hist(
            symbol=code,
            period="daily",
            start_date=start.replace("-", ""),
            end_date=end.replace("-", ""),
            adjust=_ADJUST_MAP[adjust],
        )
        if df is None or df.empty:
            return pd.DataFrame(columns=_EMPTY_DAILY)
        df = df.rename(
            columns={
                "日期": "date",
                "开盘": "open",
                "最高": "high",
                "最低": "low",
                "收盘": "close",
                "成交量": "volume",
                "成交额": "amount",
            }
        )
        df["date"] = pd.to_datetime(df["date"]).dt.normalize()
        # akshare 成交量单位为「手」，统一转为「股」以对齐手册口径
        df["volume"] = df["volume"] * 100
        return df[_EMPTY_DAILY].sort_values("date").reset_index(drop=True)
