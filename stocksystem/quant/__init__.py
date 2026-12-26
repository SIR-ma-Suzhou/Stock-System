"""L3 量化层：绩效指标、回测引擎、因子库。"""
from stocksystem.quant.backtest import BacktestResult, ma_cross_signal, run_backtest
from stocksystem.quant.metrics import evaluate

__all__ = ["BacktestResult", "run_backtest", "ma_cross_signal", "evaluate"]
