"""Stock-System CLI 入口。

用法：
    stocksystem status
    stocksystem sync --thscodes 600519.SH,000001.SZ
    stocksystem query 600519.SH --adjust qfq
"""
from __future__ import annotations

import json
import os

import typer

from stocksystem import __version__
from stocksystem.config import get_config
from stocksystem.logging import get_logger, setup_logging
from stocksystem.data.sync import sync_daily
from stocksystem.data.store import DuckDBStore
from stocksystem.indicators import compute_all
from stocksystem.predict import LLMClient, analyze as run_analyze, build_context
from stocksystem.quant import ma_cross_signal, run_backtest
from stocksystem.screening.strategies import STRATEGIES, screen as run_screen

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


@app.command()
def indicators(
    thscode: str = typer.Argument(..., help="标的代码，如 600519.SH"),
    tail: int = typer.Option(10, "--tail", help="显示最近行数"),
) -> None:
    """计算并展示技术指标（需先 sync）。"""
    cfg = get_config()
    store = DuckDBStore(cfg.db_path)
    store.ensure_schema()
    df = store.get_daily(thscode, adjust="qfq")
    if df.empty:
        typer.echo(f"no data for {thscode} (run sync first)")
        return
    ind = compute_all(df)
    cols = [
        "date", "close", "ma5", "ma20", "ma60",
        "macd_dif", "macd_dea", "kdj_k", "kdj_d", "kdj_j",
        "rsi6", "rsi24", "atr14", "boll_upper", "boll_lower",
    ]
    out = ind[cols].tail(tail)
    for c in out.columns:
        if out[c].dtype.kind in "fi":  # 仅数值列 round，避免 datetime 列告警
            out[c] = out[c].round(3)
    typer.echo(out.to_string(index=False))
    store.close()


@app.command()
def screen(
    thscode: str = typer.Argument(..., help="标的代码，如 600519.SH"),
    strategy: str = typer.Option(None, "--strategy", help="仅跑指定策略 key"),
) -> None:
    """运行选股策略（需先 sync）。"""
    cfg = get_config()
    store = DuckDBStore(cfg.db_path)
    store.ensure_schema()
    df = store.get_daily(thscode, adjust="qfq")
    if df.empty:
        typer.echo(f"no data for {thscode} (run sync first)")
        return
    ind = compute_all(df)
    results = run_screen(ind, name=strategy)
    typer.echo(f"{thscode} strategy results:")
    for key, hit in results.items():
        cn = STRATEGIES[key][0]
        typer.echo(f"  {cn:12s} ({key}) : {'HIT' if hit else '-'}")
    store.close()


@app.command()
def backtest(
    thscode: str = typer.Argument(..., help="标的代码，如 600519.SH"),
    fast: int = typer.Option(5, "--fast", help="快均线周期"),
    slow: int = typer.Option(20, "--slow", help="慢均线周期"),
) -> None:
    """运行双均线策略回测（需先 sync）。"""
    cfg = get_config()
    store = DuckDBStore(cfg.db_path)
    store.ensure_schema()
    df = store.get_daily(thscode, adjust="qfq")
    if df.empty:
        typer.echo(f"no data for {thscode} (run sync first)")
        return
    signal = ma_cross_signal(df, fast, slow)
    result = run_backtest(df, signal)
    typer.echo(f"{thscode} MA{fast}/MA{slow} backtest:")
    for k, v in result.metrics.items():
        if isinstance(v, float):
            typer.echo(f"  {k:24s}: {v:.4f}")
        else:
            typer.echo(f"  {k:24s}: {v}")
    typer.echo(f"  total trades           : {len(result.trades)}")
    store.close()


@app.command()
def analyze(thscode: str = typer.Argument(..., help="标的代码，如 600519.SH")):
    """AI 综合研判（决策仪表盘，需配置 LLM API Key）。"""
    cfg = get_config()
    store = DuckDBStore(cfg.db_path)
    store.ensure_schema()
    df = store.get_daily(thscode, adjust="qfq")
    if df.empty:
        typer.echo(f"no data for {thscode} (run sync first)")
        return
    ctx = build_context(df)
    if not (cfg.deepseek_api_key or os.getenv("LLM_API_KEY")):
        typer.echo("no LLM API key configured; technical context only:")
        typer.echo(json.dumps(ctx, ensure_ascii=False, indent=2))
        return
    llm = LLMClient()
    dashboard = run_analyze(df, llm.chat)
    typer.echo(json.dumps(dashboard, ensure_ascii=False, indent=2))
    store.close()


if __name__ == "__main__":
    app()
