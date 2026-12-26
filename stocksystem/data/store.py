"""DuckDB 存储：raw → calc → view 三层。

参考 Financial-API marketdb 的分层范式：
- raw 层：镜像上游原始数据（可追溯）
- calc 层：可重算的复权因子
- view 层：稳定对外视图 v_daily / v_daily_qfq / v_daily_hfq
"""
from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd


class DuckDBStore:
    """本地 DuckDB 行情库。"""

    def __init__(self, db_path: str) -> None:
        self.db_path = str(db_path)
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = duckdb.connect(self.db_path)

    # ---- schema ----
    def ensure_schema(self) -> None:
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS dim_symbol ("
            " thscode VARCHAR PRIMARY KEY, ticker VARCHAR, name VARCHAR)"
        )
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS raw_kline_daily ("
            " thscode VARCHAR, date DATE,"
            " open DOUBLE, high DOUBLE, low DOUBLE, close DOUBLE,"
            " volume DOUBLE, amount DOUBLE,"
            " PRIMARY KEY (thscode, date))"
        )
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS raw_adjustment_events ("
            " thscode VARCHAR, ex_date DATE,"
            " cash_div DOUBLE, share_div DOUBLE,"
            " PRIMARY KEY (thscode, ex_date))"
        )
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS calc_adjust_factor_daily ("
            " thscode VARCHAR, date DATE,"
            " backward_factor DOUBLE, forward_factor DOUBLE,"
            " PRIMARY KEY (thscode, date))"
        )
        self._ensure_views()

    def _ensure_views(self) -> None:
        self.conn.execute(
            "CREATE OR REPLACE VIEW v_daily AS "
            "SELECT thscode, date, open, high, low, close, volume, amount "
            "FROM raw_kline_daily"
        )
        self.conn.execute(
            "CREATE OR REPLACE VIEW v_daily_qfq AS "
            "SELECT r.thscode, r.date,"
            " r.open  * COALESCE(f.forward_factor, 1) AS open,"
            " r.high  * COALESCE(f.forward_factor, 1) AS high,"
            " r.low   * COALESCE(f.forward_factor, 1) AS low,"
            " r.close * COALESCE(f.forward_factor, 1) AS close,"
            " r.volume, r.amount "
            "FROM raw_kline_daily r "
            "LEFT JOIN calc_adjust_factor_daily f "
            "  ON r.thscode = f.thscode AND r.date = f.date"
        )
        self.conn.execute(
            "CREATE OR REPLACE VIEW v_daily_hfq AS "
            "SELECT r.thscode, r.date,"
            " r.open  * COALESCE(f.backward_factor, 1) AS open,"
            " r.high  * COALESCE(f.backward_factor, 1) AS high,"
            " r.low   * COALESCE(f.backward_factor, 1) AS low,"
            " r.close * COALESCE(f.backward_factor, 1) AS close,"
            " r.volume, r.amount "
            "FROM raw_kline_daily r "
            "LEFT JOIN calc_adjust_factor_daily f "
            "  ON r.thscode = f.thscode AND r.date = f.date"
        )

    # ---- write ----
    def upsert_symbol(self, thscode: str, ticker: str = "", name: str = "") -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO dim_symbol VALUES (?, ?, ?)",
            [thscode, ticker, name],
        )

    def upsert_daily(self, thscode: str, df: pd.DataFrame) -> None:
        if df is None or df.empty:
            return
        tmp = df.copy()
        tmp["thscode"] = thscode
        tmp = tmp[["thscode", "date", "open", "high", "low", "close", "volume", "amount"]]
        self.conn.register("_tmp_daily", tmp)
        self.conn.execute(
            "INSERT OR REPLACE INTO raw_kline_daily SELECT * FROM _tmp_daily"
        )
        self.conn.unregister("_tmp_daily")

    def upsert_adjustment_events(self, thscode: str, df: pd.DataFrame) -> None:
        if df is None or df.empty:
            return
        tmp = df.copy()
        tmp["thscode"] = thscode
        tmp = tmp[["thscode", "ex_date", "cash_div", "share_div"]]
        self.conn.register("_tmp_adj", tmp)
        self.conn.execute(
            "INSERT OR REPLACE INTO raw_adjustment_events SELECT * FROM _tmp_adj"
        )
        self.conn.unregister("_tmp_adj")

    def write_adjust_factors(self, thscode: str, df: pd.DataFrame) -> None:
        if df is None or df.empty:
            return
        tmp = df.copy()
        tmp["thscode"] = thscode
        tmp = tmp[["thscode", "date", "backward_factor", "forward_factor"]]
        self.conn.register("_tmp_factor", tmp)
        self.conn.execute(
            "INSERT OR REPLACE INTO calc_adjust_factor_daily SELECT * FROM _tmp_factor"
        )
        self.conn.unregister("_tmp_factor")

    # ---- read ----
    def get_daily(self, thscode: str, adjust: str = "qfq") -> pd.DataFrame:
        view = {"none": "v_daily", "qfq": "v_daily_qfq", "hfq": "v_daily_hfq"}[adjust]
        return self.conn.execute(
            f"SELECT * FROM {view} WHERE thscode = ? ORDER BY date", [thscode]
        ).df()

    def count(self, table: str) -> int:
        try:
            return int(self.conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
        except Exception:
            return 0

    def close(self) -> None:
        self.conn.close()
