"""标的代码规范化：统一 thscode（代码.交易所后缀），对应知识手册第 2 章口径。"""
from __future__ import annotations

import re


def normalize_thscode(code: str) -> str:
    """把裸代码或带前缀代码规范化为 thscode（如 600519 -> 600519.SH）。"""
    code = code.strip().upper()
    # 已是 thscode 形式
    if re.fullmatch(r"\d{5,6}\.(SH|SZ|BJ)", code):
        return code
    # 去掉可能的前缀（sh/sz/bj）
    code = re.sub(r"^(SH|SZ|BJ)\.?", "", code)
    m = re.fullmatch(r"(\d{5,6})", code)
    if not m:
        raise ValueError(f"无法识别的股票代码: {code!r}")
    digits = m.group(1)
    return f"{digits}.{exchange_of(digits)}"


def exchange_of(code: str) -> str:
    """按代码前缀推断交易所后缀。"""
    if code.startswith(("6", "9")):  # 沪市 A/B 股、科创板
        return "SH"
    if code.startswith(("4", "8")):  # 北交所
        return "BJ"
    return "SZ"  # 深市（0/2/3 开头）


def ticker(thscode: str) -> str:
    """返回纯代码（无交易所后缀）。"""
    return thscode.split(".")[0]


def is_a_stock(thscode: str) -> bool:
    """判断是否 A 股（600/601/603/605/688/000/001/002/003/300/301 等）。"""
    code = ticker(thscode)
    return code.startswith(
        ("600", "601", "603", "605", "688", "689",
         "000", "001", "002", "003", "300", "301")
    )
