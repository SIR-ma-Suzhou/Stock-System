"""通知渠道：通用 webhook + 决策仪表盘格式化。

参考 daily_stock_analysis 的多渠道 sender，当前先落地「企微 markdown」与「飞书 text」
两种最常用格式；其它渠道（钉钉/Telegram/邮件）后续按同一接口扩展。
"""
from __future__ import annotations

import requests


def format_dashboard_markdown(dashboard: dict, symbol: str) -> str:
    """把决策仪表盘 dict 渲染为 markdown 文本。"""
    return (
        f"## {symbol} 决策仪表盘\n"
        f"- 评分：**{dashboard['score']}** / 100\n"
        f"- 趋势：{dashboard['trend']}\n"
        f"- 信号：**{dashboard['signal']}**\n"
        f"- 支撑 / 压力：{dashboard['support']} / {dashboard['resistance']}\n"
        f"- 风险：{dashboard['risk']}\n"
        f"- 总结：{dashboard['summary']}\n"
        f"> 仅供学习研究，不构成投资建议。"
    )


def send_wecom_webhook(url: str, markdown: str) -> dict:
    """企业微信群机器人（markdown）。"""
    resp = requests.post(
        url,
        json={"msgtype": "markdown", "markdown": {"content": markdown}},
        timeout=10,
    )
    resp.raise_for_status()
    return resp.json()


def send_feishu_webhook(url: str, title: str, text: str) -> dict:
    """飞书群机器人（text）。"""
    resp = requests.post(
        url,
        json={"msg_type": "text", "content": {"text": f"{title}\n{text}"}},
        timeout=10,
    )
    resp.raise_for_status()
    return resp.json()
