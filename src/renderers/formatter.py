"""Formatters for personal WeChat messages and WeChat Official Account HTML articles."""

from __future__ import annotations

import html
from datetime import datetime
from typing import Any

import pytz

from src.config import get_settings

BJT = pytz.timezone("Asia/Shanghai")


def format_personal_wechat_markdown(
    mode: str,
    analysis: dict[str, Any],
    us_market: list[dict[str, Any]],
    ashare_market: dict[str, Any],
) -> str:
    """Format concise, high-density markdown for WxPusher / WeCom."""
    settings = get_settings()
    now_str = datetime.now(BJT).strftime("%m-%d %H:%M")
    title = analysis.get("report_title", "宏观股票情报")
    temp = analysis.get("market_temperature", "未知")
    conclusion = analysis.get("core_conclusion", "")
    outlook = analysis.get("strategy_outlook", "")
    signals = analysis.get("signals", [])

    lines: list[str] = [
        f"## {title}",
        f"> 时间：{now_str} BJT ｜ 市场温度：**{temp}**",
        "",
        "### ⚡ 60秒核心结论",
        conclusion,
        "",
    ]

    if us_market:
        key_us = [m for m in us_market if m["symbol"] in {"^IXIC", "^SOX", "NVDA", "MU", "GC=F", "BTC-USD", "^TNX"}]
        us_str = " ｜ ".join(f"{m['name'].split(' ')[0]} {m['change_pct']:+.2f}%" for m in key_us)
        if us_str:
            lines.append(f"**🌍 外围锚点**：{us_str}")
            lines.append("")

    ashare_indices = ashare_market.get("indices", [])
    if ashare_indices:
        a_str = " ｜ ".join(f"{i['name']} {i['change_pct']:+.2f}%" for i in ashare_indices[:4])
        lines.append(f"**🇨🇳 A股指数**：{a_str}")
        lines.append("")

    if signals:
        lines.append("### 📊 利好 / 利空深度拆解")
        for idx, sig in enumerate(signals, start=1):
            sentiment = sig.get("sentiment", "🟡 中性分化")
            level = sig.get("impact_level", "B")
            summary = sig.get("event_summary", "")
            details = sig.get("event_details", "")
            logic = sig.get("transmission_logic", "")
            sectors = sig.get("affected_sectors", {})
            us_sec = "、".join(sectors.get("us", [])) or "无"
            a_sec = "、".join(sectors.get("a_share", [])) or "无"
            source_name = sig.get("source_name", "")
            source_url = sig.get("source_url", "")

            lines.append(f"**{idx}. [{level}级] {sentiment}｜{summary}**")
            if details:
                lines.append(f"- **事件细节**：{details}")
            lines.append(f"- **传导分析**：{logic}")
            lines.append(f"- **受影响板块**：美股({us_sec}) ｜ A股({a_sec})")
            if source_url:
                label = source_name or "查看原文"
                lines.append(f"- 来源：[{label}]({source_url})")
            elif source_name:
                lines.append(f"- 来源：{source_name}")
            lines.append("")

    if outlook:
        lines.extend(["### 🎯 策略与风控", outlook, ""])

    if settings.dashboard_url:
        lines.append(f"🔗 [点击打开交互式宏观情报看板]({settings.dashboard_url})")

    return "\n".join(lines)


def format_wechat_oa_html(
    analysis: dict[str, Any],
    us_market: list[dict[str, Any]],
    ashare_market: dict[str, Any],
) -> str:
    """Format inline-styled HTML suitable for WeChat Official Account Draft Box."""
    now_str = datetime.now(BJT).strftime("%Y-%m-%d %H:%M")
    title = html.escape(analysis.get("report_title", "每日宏观与产业复盘"))
    temp = html.escape(analysis.get("market_temperature", "震荡分化"))
    conclusion = html.escape(analysis.get("core_conclusion", ""))
    outlook = html.escape(analysis.get("strategy_outlook", ""))
    signals = analysis.get("signals", [])

    signal_blocks: list[str] = []
    for idx, sig in enumerate(signals, start=1):
        sentiment = sig.get("sentiment", "🟡 中性分化")
        badge_color = "#d93025" if "利好" in sentiment else ("#188038" if "利空" in sentiment else "#b06000")
        level = html.escape(sig.get("impact_level", "B"))
        summary = html.escape(sig.get("event_summary", ""))
        details = html.escape(sig.get("event_details", ""))
        logic = html.escape(sig.get("transmission_logic", ""))
        sectors = sig.get("affected_sectors", {})
        us_sec = html.escape("、".join(sectors.get("us", [])) or "无")
        a_sec = html.escape("、".join(sectors.get("a_share", [])) or "无")
        source_name = html.escape(sig.get("source_name", ""))
        details_html = (
            f'<p style="margin:0 0 8px 0;font-size:14px;line-height:1.65;color:#1f2937;">'
            f"<strong>📰 事件细节：</strong>{details}</p>"
            if details
            else ""
        )
        source_html = (
            f'<p style="margin:6px 0 0 0;font-size:12px;color:#6b7280;">来源：{source_name}</p>'
            if source_name
            else ""
        )

        signal_blocks.append(
            f"""
            <section style="margin-bottom:16px;padding:14px;border-radius:8px;background:#f8f9fa;border-left:4px solid {badge_color};">
              <p style="margin:0 0 8px 0;font-size:15px;font-weight:bold;color:#1f2937;">
                {idx}. <span style="color:{badge_color};">[{level}级] {html.escape(sentiment)}</span> · {summary}
              </p>
              {details_html}
              <p style="margin:0 0 6px 0;font-size:14px;line-height:1.65;color:#374151;">
                <strong>🧠 传导分析：</strong>{logic}
              </p>
              <p style="margin:0;font-size:13px;color:#4b5563;">
                <strong>受影响板块：</strong>美股（{us_sec}）｜ A股（{a_sec}）
              </p>
              {source_html}
            </section>
            """
        )

    us_rows = "".join(
        f"<tr><td style='padding:6px 8px;border-bottom:1px solid #eee;'>{html.escape(m['name'])}</td>"
        f"<td style='padding:6px 8px;border-bottom:1px solid #eee;text-align:right;'>{m['price']}</td>"
        f"<td style='padding:6px 8px;border-bottom:1px solid #eee;text-align:right;color:{'#d93025' if m['change_pct']>=0 else '#188038'};'>{m['change_pct']:+.2f}%</td></tr>"
        for m in us_market
    )

    ashare_rows = "".join(
        f"<tr><td style='padding:6px 8px;border-bottom:1px solid #eee;'>{html.escape(i['name'])}</td>"
        f"<td style='padding:6px 8px;border-bottom:1px solid #eee;text-align:right;'>{i['price']}</td>"
        f"<td style='padding:6px 8px;border-bottom:1px solid #eee;text-align:right;color:{'#d93025' if i['change_pct']>=0 else '#188038'};'>{i['change_pct']:+.2f}%</td></tr>"
        for i in ashare_market.get("indices", [])
    )

    return f"""
    <section style="font-family:-apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif;max-width:680px;margin:0 auto;padding:12px;color:#111827;">
      <p style="font-size:12px;color:#6b7280;margin-bottom:12px;">生成时间：{now_str} BJT ｜ 市场温度：{temp}</p>
      <section style="padding:14px;background:#eef2ff;border-radius:8px;margin-bottom:18px;">
        <p style="margin:0 0 6px 0;font-size:15px;font-weight:bold;color:#1e3a8a;">⚡ 60秒核心结论</p>
        <p style="margin:0;font-size:14px;line-height:1.7;color:#1e293b;">{conclusion}</p>
      </section>

      <p style="font-size:16px;font-weight:bold;margin:18px 0 10px 0;color:#111827;">📊 宏观与产业利空利好拆解</p>
      {''.join(signal_blocks)}

      <p style="font-size:16px;font-weight:bold;margin:18px 0 10px 0;color:#111827;">🌍 跨市场行情锚点</p>
      <table style="width:100%;border-collapse:collapse;font-size:13px;margin-bottom:16px;">
        <thead><tr style="background:#f3f4f6;"><th style="padding:6px 8px;text-align:left;">标的</th><th style="padding:6px 8px;text-align:right;">最新</th><th style="padding:6px 8px;text-align:right;">涨跌幅</th></tr></thead>
        <tbody>{ashare_rows}{us_rows}</tbody>
      </table>

      <section style="padding:14px;background:#fef3c7;border-radius:8px;margin-top:16px;">
        <p style="margin:0 0 6px 0;font-size:15px;font-weight:bold;color:#92400e;">🎯 策略与风险提示</p>
        <p style="margin:0;font-size:14px;line-height:1.7;color:#78350f;">{outlook}</p>
      </section>
      <p style="font-size:12px;color:#9ca3af;margin-top:20px;text-align:center;">以上内容由 AI 自动采集全球公开财经数据并推演生成，仅供投研参考，不构成投资建议。</p>
    </section>
    """.strip()
