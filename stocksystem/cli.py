"""Stock-System CLI 入口。

用法：
    stocksystem status
    stocksystem sync --thscodes 600519.SH,000001.SZ
    stocksystem query 600519.SH --adjust qfq
"""
from __future__ import annotations

import typer

from stocksystem import __version__
from stocksystem.config import get_config
from stocksystem.logging import get_logger, setup_logging
from stocksystem.data.sync import sync_daily
from stocksystem.data.store import DuckDBStore

app = typer.Typer(help="Stock-System 个人同花顺炒股辅助系统")
log = get_logger("stocksystem.cli")


@app.callback()
def _callback() -> None:
    setup_logging()


@app.command()
def status() -> None:
    """显示配置与本地数据状态。"""
    cfg = get_config()
    typer.echo(f"version     : {__version__}")
    typer.echo(f"db_path     : {cfg.db_path}")
    typer.echo(
        f"hithink key : {'configured' if cfg.hithink_api_key else 'NOT set (will use free fallback)'}"
    )
    typer.echo(f"base_url    : {cfg.hithink_base_url}")
    typer.echo(f"fallback    : {'on' if cfg.enable_free_fallback else 'off'}")

    store = DuckDBStore(cfg.db_path)
    store.ensure_schema()
    typer.echo(f"symbols     : {store.count('dim_symbol')}")
    typer.echo(f"daily rows  : {store.count('raw_kline_daily')}")
    store.close()


@app.command()
def sync(
    thscodes: str = typer.Option(
        ..., "--thscodes", help="标的代码，逗号分隔，如 600519.SH,000001.SZ"
    ),
    start: str = typer.Option("2015-01-01", "--start", help="起始日期 YYYY-MM-DD"),
    end: str = typer.Option(None, "--end", help="结束日期（默认今天）"),
) -> None:
    """同步日线数据到本地 DuckDB。"""
    cfg = get_config()
    store = DuckDBStore(cfg.db_path)
    store.ensure_schema()
    codes = [c.strip() for c in thscodes.split(",") if c.strip()]
    for code in codes:
        typer.echo(f"syncing {code} ...")
        sync_daily(cfg, store, thscode=code, start=start, end=end)
    store.close()
    typer.echo("sync done")


@app.command()
def query(
    thscode: str = typer.Argument(..., help="标的代码，如 600519.SH"),
    adjust: str = typer.Option("qfq", "--adjust", help="复权：none/qfq/hfq"),
    tail: int = typer.Option(10, "--tail", help="显示最近行数"),
) -> None:
    """查询本地日线数据。"""
    cfg = get_config()
    store = DuckDBStore(cfg.db_path)
    store.ensure_schema()
    df = store.get_daily(thscode, adjust=adjust)
    if df.empty:
        typer.echo(f"no data for {thscode} (run sync first)")
        return
    typer.echo(df.tail(tail).to_string(index=False))
    store.close()


if __name__ == "__main__":
    app()
