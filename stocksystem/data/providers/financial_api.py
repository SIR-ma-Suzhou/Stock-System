"""同花顺 Financial-API 数据源（主源）。

接口契约见 Reference-Items/Financial-API-main/docs/api/a-share/：
- 历史日线：GET /api/a-share/prices/historical
- 复权事件：GET /api/a-share/corporate-actions/adjustment-factors
统一响应信封 {code, message, request_id, data}，业务成功需 code == 0。
"""
from __future__ import annotations

import time

import pandas as pd
import requests

from stocksystem.config import get_config
from stocksystem.data.providers.base import BaseFetcher

RETRY_CODES = {4001, 5001, 5002, 5003}
MAX_RETRIES = 3
_ADJUST_MAP = {"none": "none", "qfq": "forward", "hfq": "backward"}

_EMPTY_DAILY = ["date", "open", "high", "low", "close", "volume", "amount"]


class FinancialApiFetcher(BaseFetcher):
    name = "financial-api"
    priority = 0

    def __init__(self) -> None:
        super().__init__()
        self.cfg = get_config()
        self.session = requests.Session()

    def _get(self, path: str, params: dict) -> dict:
        url = f"{self.cfg.hithink_base_url}{path}"
        headers = {"X-api-key": self.cfg.hithink_api_key, "Accept": "application/json"}
        for attempt in range(MAX_RETRIES):
            resp = self.session.get(url, params=params, headers=headers, timeout=30)
            if resp.status_code != 200:
                raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:200]}")
            envelope = resp.json()
            code = envelope.get("code")
            if code == 0:
                return envelope.get("data") or {}
            if code in RETRY_CODES:
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(f"业务错误 code={code}: {envelope.get('message')}")
        raise RuntimeError("重试耗尽")

    @staticmethod
    def _to_ms(date_str: str) -> int:
        return int(pd.Timestamp(date_str).timestamp() * 1000)

    def get_daily(self, thscode, start, end, adjust="qfq"):
        data = self._get(
            "/api/a-share/prices/historical",
            {
                "thscode": thscode,
                "interval": "1d",
                "start": self._to_ms(start),
                "end": self._to_ms(end),
                "adjust": _ADJUST_MAP[adjust],
            },
        )
        items = data.get("item") or []
        if not items:
            return pd.DataFrame(columns=_EMPTY_DAILY)
        df = pd.DataFrame(items).rename(
            columns={
                "date_ms": "date",
                "open_price": "open",
                "high_price": "high",
                "low_price": "low",
                "close_price": "close",
                "turnover": "amount",
            }
        )
        df["date"] = pd.to_datetime(df["date"], unit="ms").dt.normalize()
        return (
            df[_EMPTY_DAILY].sort_values("date").reset_index(drop=True)
        )

    def get_adjustment_factors(self, thscode):
        data = self._get(
            "/api/a-share/corporate-actions/adjustment-factors",
            {"thscode": thscode},
        )
        items = data.get("item") or []
        if not items:
            return pd.DataFrame(columns=["ex_date", "cash_div", "share_div"])
        df = pd.DataFrame(items).rename(
            columns={
                "ex_date_ms": "ex_date",
                "dividend_per_share": "cash_div",
                "per_share_bonus": "share_div",
            }
        )
        df["ex_date"] = pd.to_datetime(df["ex_date"], unit="ms").dt.normalize()
        return df[["ex_date", "cash_div", "share_div"]].sort_values("ex_date")
