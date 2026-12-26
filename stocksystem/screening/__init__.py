"""L2 选股层：统一 check 接口 + 策略注册表。"""
from stocksystem.screening.strategies import STRATEGIES, screen

__all__ = ["STRATEGIES", "screen"]
