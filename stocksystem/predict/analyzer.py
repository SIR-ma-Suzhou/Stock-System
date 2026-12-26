"""AI 决策仪表盘：技术面事实 → LLM 综合研判 → 结构化 JSON。

参考 daily_stock_analysis 的 GeminiAnalyzer：技术面规则计算（非 LLM）作为事实输入，
LLM 输出严格 JSON 的「决策仪表盘」，并做完整性校验。
"""
from __future__ import annotations

import json
from typing import Callable

import pandas as pd

from stocksystem.indicators import compute_all

SYSTEM_PROMPT = """你是专业的 A 股投资分析助手。请根据提供的技术指标数据，输出严格 JSON（不要 markdown 代码块、不要多余文字），格式：
{
  "score": 0-100 的整数评分,
  "trend": "上涨"或"下跌"或"震荡",
  "signal": "强烈买入"或"买入"或"观望"或"减仓"或"卖出",
  "support": 支撑位数字,
  "resistance": 压力位数字,
  "risk": "风险提示一句话",
  "summary": "一句话总结"
}"""

REQUIRED_FIELDS = ["score", "trend", "signal", "support", "resistance", "risk", "summary"]


def build_context(df: pd.DataFrame) -> dict:
    """从日线计算技术面事实，作为 LLM 输入。"""
    ind = compute_all(df)
    last = ind.iloc[-1]

    def r(name):
        v = last.get(name)
        return round(float(v), 3) if v is not None and pd.notna(v) else None

    return {
        "latest_close": r("close"),
        "ma5": r("ma5"),
        "ma10": r("ma10"),
        "ma20": r("ma20"),
        "ma60": r("ma60"),
        "macd_dif": r("macd_dif"),
        "macd_dea": r("macd_dea"),
        "kdj_k": r("kdj_k"),
        "kdj_d": r("kdj_d"),
        "rsi6": r("rsi6"),
        "rsi24": r("rsi24"),
        "atr14": r("atr14"),
        "boll_upper": r("boll_upper"),
        "boll_lower": r("boll_lower"),
    }


def parse_dashboard(raw: str) -> dict:
    """解析 LLM 输出为决策仪表盘 dict，含完整性校验。"""
    text = raw.strip()
    if text.startswith("```"):
        parts = text.split("```")
        text = parts[1].strip() if len(parts) > 1 else text
        if text.startswith("json"):
            text = text[4:].strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        s, e = text.find("{"), text.rfind("}")
        if s == -1 or e == -1:
            raise ValueError(f"无法解析 LLM 输出: {raw[:200]!r}")
        data = json.loads(text[s : e + 1])
    missing = [k for k in REQUIRED_FIELDS if k not in data]
    if missing:
        raise ValueError(f"决策仪表盘缺字段: {missing}")
    return data


def analyze(df: pd.DataFrame, generate: Callable[[list[dict]], str]) -> dict:
    """综合分析：构建上下文 → 调 LLM → 解析为决策仪表盘。

    参数 generate 为可注入的 LLM 调用函数（messages -> str），便于测试。
    """
    ctx = build_context(df)
    user = "技术指标数据如下（JSON）：\n" + json.dumps(ctx, ensure_ascii=False)
    raw = generate(
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user},
        ]
    )
    return parse_dashboard(raw)
