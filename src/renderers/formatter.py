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
        lines.append(f"🗼 [点击打开「晨昏守灯人」宏观情报看板]({settings.dashboard_url})")

    return "\n".join(lines)


def format_wechat_oa_html(
    analysis: dict[str, Any],
    us_market: list[dict[str, Any]],
    ashare_market: dict[str, Any],
) -> str:
    """Format rich inline-styled HTML suitable for PushPlus (WeChat HTML) & WeChat OA Draft Box."""
    settings = get_settings()
    now_str = datetime.now(BJT).strftime("%Y-%m-%d %H:%M")
    title = html.escape(analysis.get("report_title", "每日宏观与产业研报").replace("`", ""))
    temp = html.escape(analysis.get("market_temperature", "震荡分化"))
    conclusion = html.escape(analysis.get("core_conclusion", "").replace("`", ""))
    outlook = html.escape(analysis.get("strategy_outlook", "").replace("`", ""))
    signals = analysis.get("signals", [])

    signal_blocks: list[str] = []
    for idx, sig in enumerate(signals, start=1):
        sentiment = sig.get("sentiment", "🟡 中性分化")
        badge_color = "#dc2626" if "利好" in sentiment else ("#059669" if "利空" in sentiment else "#d97706")
        badge_bg = "#fef2f2" if "利好" in sentiment else ("#ecfdf5" if "利空" in sentiment else "#fffbeb")
        level = html.escape(sig.get("impact_level", "B"))
        summary = html.escape(sig.get("event_summary", "").replace("`", ""))
        details = html.escape(sig.get("event_details", "").replace("`", ""))
        logic = html.escape(sig.get("transmission_logic", "").replace("`", ""))
        sectors = sig.get("affected_sectors", {})
        us_sec = html.escape("、".join(sectors.get("us", [])) or "无")
        a_sec = html.escape("、".join(sectors.get("a_share", [])) or "无")
        source_name = html.escape(sig.get("source_name", ""))
        source_url = html.escape(sig.get("source_url", ""))

        details_html = (
            f'<div style="margin:8px 0;padding:10px 12px;background:#ffffff;border-radius:6px;border:1px solid #e5e7eb;font-size:13.5px;line-height:1.65;color:#1f2937;">'
            f'<strong style="color:#111827;">📌 新闻细节：</strong>{details}</div>'
            if details
            else ""
        )
        if source_url:
            source_html = (
                f'<p style="margin:8px 0 0 0;font-size:12px;">'
                f'<a href="{source_url}" style="color:#4f46e5;text-decoration:none;">📰 来源：{source_name or "查看原文"} ↗</a></p>'
            )
        elif source_name:
            source_html = f'<p style="margin:8px 0 0 0;font-size:12px;color:#6b7280;">📰 来源：{source_name}</p>'
        else:
            source_html = ""

        signal_blocks.append(
            f"""
            <section style="margin-bottom:14px;padding:14px;border-radius:10px;background:#f8fafc;border:1px solid #e2e8f0;border-left:4px solid {badge_color};text-align:left;">
              <p style="margin:0 0 8px 0;font-size:15px;font-weight:700;color:#0f172a;line-height:1.5;text-align:left;"><span style="display:inline-block;padding:2px 7px;border-radius:4px;background:{badge_bg};color:{badge_color};font-size:12px;margin-right:8px;vertical-align:middle;">{level}级 · {html.escape(sentiment)}</span><span style="vertical-align:middle;">{idx}. {summary}</span></p>
              {details_html}
              <p style="margin:6px 0;font-size:13.5px;line-height:1.65;color:#334155;text-align:left;">
                <strong style="color:#0f172a;">🧠 传导分析：</strong>{logic}
              </p>
              <p style="margin:6px 0 0 0;font-size:12.5px;color:#475569;text-align:left;">
                <strong>🏷️ 板块映射：</strong>美股（{us_sec}）｜ A股（{a_sec}）
              </p>
              {source_html}
            </section>
            """
        )

    us_rows = "".join(
        f"<tr><td style='padding:7px 8px;border-bottom:1px solid #e5e7eb;color:#1f2937;'>{html.escape(m['name'])}</td>"
        f"<td style='padding:7px 8px;border-bottom:1px solid #e5e7eb;text-align:right;font-weight:600;'>{m['price']}</td>"
        f"<td style='padding:7px 8px;border-bottom:1px solid #e5e7eb;text-align:right;font-weight:700;color:{'#dc2626' if m['change_pct']>=0 else '#059669'};'>{m['change_pct']:+.2f}%</td></tr>"
        for m in us_market
    )

    ashare_rows = "".join(
        f"<tr><td style='padding:7px 8px;border-bottom:1px solid #e5e7eb;color:#1f2937;'>{html.escape(i['name'])}</td>"
        f"<td style='padding:7px 8px;border-bottom:1px solid #e5e7eb;text-align:right;font-weight:600;'>{i['price']}</td>"
        f"<td style='padding:7px 8px;border-bottom:1px solid #e5e7eb;text-align:right;font-weight:700;color:{'#dc2626' if i['change_pct']>=0 else '#059669'};'>{i['change_pct']:+.2f}%</td></tr>"
        for i in ashare_market.get("indices", [])
    )

    follow_card = """
      <section style="margin:16px 0 6px 0;padding:14px 16px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;text-align:left;">
        <p style="margin:0 0 6px 0;font-size:14px;font-weight:700;color:#0f172a;">⭐ 设为星标，不错过每日晨昏情报</p>
        <p style="margin:0;font-size:12.5px;line-height:1.7;color:#475569;">
          ☀️ <strong>07:00 晨观</strong>（周二至周六）：美股收盘 + 海外硬科技一手信号 + A股开盘映射<br/>
          🌙 <strong>18:00 昏复</strong>（周一至周五）：A股资金主线 + 跨市场宏观情报速递<br/>
          💬 觉得有启发，欢迎<strong>点赞 / 转发</strong>给一起看盘的朋友。
        </p>
      </section>
    """

    return f"""
    <section style="font-family:-apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif;max-width:680px;margin:0 auto;padding:12px;color:#0f172a;background:#ffffff;">
      <section style="padding:16px;background:linear-gradient(135deg,#1e1b4b,#312e81);border-radius:12px;margin-bottom:16px;color:#ffffff;">
        <div style="font-size:12px;opacity:0.85;margin-bottom:6px;">🗼 晨昏守灯人 ｜ {now_str} BJT ｜ 市场温度：{temp}</div>
        <div style="font-size:18px;font-weight:700;margin-bottom:10px;">{title}</div>
        <div style="font-size:14px;line-height:1.7;color:#e0e7ff;"><strong>⚡ 核心结论：</strong>{conclusion}</div>
      </section>

      <p style="font-size:16px;font-weight:700;margin:16px 0 10px 0;color:#0f172a;">📊 核心一手情报与利空利好拆解</p>
      {''.join(signal_blocks)}

      <p style="font-size:16px;font-weight:700;margin:18px 0 10px 0;color:#0f172a;">🌍 跨市场行情锚点（含黄金 / 美股 / A股）</p>
      <table style="width:100%;border-collapse:collapse;font-size:13px;margin-bottom:16px;border:1px solid #e5e7eb;border-radius:8px;overflow:hidden;">
        <thead><tr style="background:#f1f5f9;color:#334155;"><th style="padding:8px;text-align:left;">标的</th><th style="padding:8px;text-align:right;">最新</th><th style="padding:8px;text-align:right;">涨跌幅</th></tr></thead>
        <tbody>{ashare_rows}{us_rows}</tbody>
      </table>

      <section style="padding:14px;background:#fffbeb;border:1px solid #fde68a;border-radius:10px;margin-top:16px;">
        <p style="margin:0 0 6px 0;font-size:15px;font-weight:700;color:#92400e;">🎯 策略与风控提示</p>
        <p style="margin:0;font-size:14px;line-height:1.7;color:#78350f;">{outlook}</p>
      </section>
      {follow_card}
      <p style="font-size:11px;color:#94a3b8;margin-top:16px;text-align:center;">晨昏守灯人 · 晨观大洋风云，昏复今日主线｜以上内容由 AI 结合全球公开数据与核心一手动态自动生成，仅供投研参考。</p>
    </section>
    """.strip()
