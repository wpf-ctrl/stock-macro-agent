"""Gemini-powered Top-down macro & supply-chain intelligence analyzer."""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime
from typing import Any

import pytz
from google import genai
from google.genai import types

from src.config import get_settings

logger = logging.getLogger(__name__)
BJT = pytz.timezone("Asia/Shanghai")

SYSTEM_INSTRUCTION = """你是一位具备全球视野的顶级宏观与硬科技产业研究员（风格类似“口罩哥研报60秒”：高信息密度、拒绝空话套话、用具体事实与时间节点说话）。
你的核心能力是【基于新闻原貌的深度事实提炼 + 自上而下（Top-down）跨市场传导推演】：
1. 重点盯紧：全球宏观流动性（美联储利率/美债收益率/美元指数/汇率）、海外硬科技与AI算力风向（英伟达/台积电/半导体设备）、存储芯片周期（美光/海力士/半导体供应链）、地缘政治与出口管制、加密风险偏好锚（BTC），以及国内重磅政策与主力资金主线。
2. 不纠结单只个股的琐碎涨跌，只抓能引发板块或大盘级别波动的宏观与产业大消息。
3. 严格按 A 股习惯标注情绪：🔴 利好（看多/涨）、🟢 利空（看空/跌）、🟡 中性分化。
4. 【严禁写空洞的一句话总结！】每一条核心情报必须严格包含以下维度：
   - event_summary: 精炼有力的标题（15-28字）
   - event_details: 【新闻关键细节】（80-160字！必须从输入新闻中提取具体事实：人物原话/表态、法案或政策条款、具体生效时间/截止时间节点、涉及金额/涨跌幅/数据、涉及国家或巨头名称；若新闻原文未提及某项细节，不要编造，如实提炼原文已有核心事实）
   - sentiment: 必须是 "🔴 利好"、"🟢 利空" 或 "🟡 中性分化" 之一
   - impact_level: 必须是 "S"（系统性/大级别）、"A"（重要产业/政策级）或 "B"（一般参考）之一
   - transmission_logic: 【深度传导与利空利好分析】（80-150字！必须紧扣上述事件细节展开：说清短期估值/情绪冲击 vs 中长期订单/成本/供应链替代逻辑，明确指出哪些细分环节受损、哪些细分环节反而受益）
   - affected_sectors: {"us": ["..."], "a_share": ["..."]} 受影响的美股与A股细分板块
   - source_name: 对应原始新闻的来源名称（如 CNBC Top News）
   - source_url: 对应原始新闻的原文链接（直接复用输入中的 link 字段，无则为空字符串）

你必须严格输出合法的 JSON 对象，不要包含 Markdown 代码块之外的多余解释。"""


def _build_prompt(
    mode: str,
    us_market: list[dict[str, Any]],
    ashare_market: dict[str, Any],
    news_items: list[dict[str, Any]],
) -> str:
    now_str = datetime.now(BJT).strftime("%Y-%m-%d %H:%M BJT")
    mode_desc = {
        "morning_us": "【06:15 美股收盘硬核早报】美股刚收盘，请提炼隔夜美股/AI/存储/流动性核心信号，并推演对今日09:30 A股开盘与主线板块的映射影响。",
        "afternoon_ashare": "【16:00 A股盘后深度复盘】结合今日A股指数与行业板块资金表现、以及日内最新宏观/产业快讯，总结今日主线成因并给出次日策略推演（将用于生成公众号图文）。",
        "premarket_us": "【21:00 美股盘前风向提醒】汇总晚间欧美宏观数据预期、盘前重大科技/政策动态及对美股与A50夜盘的风向指引。",
        "intraday_alert": "【盘中突发重大情报扫描】请严格降噪！只有出现真正达到 S 级或 A 级的重大政策突变、海外制裁/关税、美联储突发发言、产业链重磅大单/涨价函时，才将 has_alert 设为 true；普通新闻一律过滤并设为 false。",
    }.get(mode, "宏观股票情报分析")

    trimmed_news = [
        {
            "source": n["source"],
            "category": n["category"],
            "title": n["title"],
            "summary": n["summary"][:500],
            "link": n.get("link", ""),
            "published": n["published"],
        }
        for n in news_items[:32]
    ]

    schema_hint = """
请严格返回如下 JSON 结构：
{
  "report_title": "简短有力的标题（20字以内）",
  "has_alert": true,
  "market_temperature": "偏暖 / 震荡分化 / 偏冷",
  "core_conclusion": "60秒核心结论（150-240字，高密度总结今日全球流动性、核心事件细节与主线矛盾，带具体数据或关键点）",
  "signals": [
    {
      "event_summary": "精炼事件标题（15-28字）",
      "event_details": "80-160字的新闻核心事实细节：包括关键人物声明/原话、具体时间节点（如生效/截止时间）、涉及金额/数据与条款背景，严禁一句带过",
      "sentiment": "🔴 利好",
      "impact_level": "S",
      "transmission_logic": "80-150字的深度传导分析：拆解短期情绪/估值冲击与中长期订单/成本/国产替代逻辑，说明利好与利空具体落在哪些环节",
      "affected_sectors": {
        "us": ["半导体", "AI算力"],
        "a_share": ["光模块", "存储芯片"]
      },
      "source_name": "CNBC Top News",
      "source_url": "https://..."
    }
  ],
  "strategy_outlook": "今日/次日操作策略、重点观察指标与风险提示（120-200字）"
}
注意：signals 精选 4 到 6 条最有价值的（如果是 intraday_alert 且无重大突发，signals 可为空数组且 has_alert 为 false）。
"""

    return (
        f"当前时间: {now_str}\n"
        f"任务模式: {mode_desc}\n\n"
        f"=== 美股与全球宏观行情快照 ===\n{json.dumps(us_market, ensure_ascii=False)}\n\n"
        f"=== A股盘面与板块资金快照 ===\n{json.dumps(ashare_market, ensure_ascii=False)}\n\n"
        f"=== 最新海外与国内快讯 ({len(trimmed_news)}条) ===\n{json.dumps(trimmed_news, ensure_ascii=False)}\n\n"
        f"{schema_hint}"
    )


def _mock_analysis(mode: str, us_market: list[dict[str, Any]], news_items: list[dict[str, Any]]) -> dict[str, Any]:
    """Fallback dry-run output when GEMINI_API_KEY is absent or --dry-run is enabled."""
    now_str = datetime.now(BJT).strftime("%m-%d %H:%M")
    return {
        "report_title": f"[{mode}] 宏观情报演练 ({now_str})",
        "has_alert": mode != "intraday_alert",
        "market_temperature": "震荡分化",
        "core_conclusion": (
            f"【演练模式】已成功采集 {len(us_market)} 个全球核心标的与 {len(news_items)} 条海外/国内快讯。"
            "配置 GEMINI_API_KEY 后将自动由 Gemini 进行高密度跨市场传导推演。"
        ),
        "signals": [
            {
                "event_summary": news_items[0]["title"] if news_items else "示例：美债收益率波动与AI算力资本开支跟踪",
                "event_details": news_items[0]["summary"][:160] if news_items else "演练模式示例细节：美债10年期收益率维持高位，北美云厂商维持AI算力资本开支指引。",
                "sentiment": "🔴 利好",
                "impact_level": "A",
                "transmission_logic": "海外算力资本开支维持高位，直接映射国内光模块、PCB及存储芯片供应链景气度。",
                "affected_sectors": {
                    "us": ["AI算力", "存储芯片"],
                    "a_share": ["光模块(CPO)", "存储芯片", "半导体设备"],
                },
                "source_name": news_items[0]["source"] if news_items else "示例源",
                "source_url": news_items[0].get("link", "") if news_items else "",
            }
        ],
        "strategy_outlook": "紧盯纳指与10年期美债收益率锚定效应，A股聚焦高景气硬科技与政策催化主线。",
    }


def analyze_intelligence(
    mode: str,
    us_market: list[dict[str, Any]],
    ashare_market: dict[str, Any],
    news_items: list[dict[str, Any]],
    dry_run: bool = False,
) -> dict[str, Any]:
    """Run Gemini analysis and return structured intelligence dict."""
    settings = get_settings()
    if dry_run or not settings.gemini_api_key:
        if not dry_run:
            logger.warning("GEMINI_API_KEY not set; falling back to mock analysis.")
        return _mock_analysis(mode, us_market, news_items)

    client = genai.Client(
        api_key=settings.gemini_api_key,
        http_options=types.HttpOptions(api_version="v1beta", timeout=90000),
    )
    prompt = _build_prompt(mode, us_market, ashare_market, news_items)

    candidate_models = list(
        dict.fromkeys(
            [
                settings.gemini_model,
                "gemini-3.5-flash",
                "gemini-3.1-flash-lite",
                "gemini-3.6-flash",
                "gemini-flash-latest",
                "gemini-flash-lite-latest",
            ]
        )
    )

    last_error: Exception | None = None
    response = None
    for model_name in candidate_models:
        for attempt in range(2):
            try:
                logger.info("Calling Gemini model: %s (attempt %d)", model_name, attempt + 1)
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_INSTRUCTION,
                        response_mime_type="application/json",
                        temperature=0.3,
                    ),
                )
                break
            except Exception as exc:
                last_error = exc
                err_str = str(exc)
                if attempt == 0 and ("503" in err_str or "504" in err_str or "UNAVAILABLE" in err_str):
                    logger.warning("Gemini model %s transient error (%s); retrying in 4s...", model_name, exc)
                    time.sleep(4)
                    continue
                logger.warning("Gemini model %s failed (%s); trying next fallback.", model_name, exc)
                break
        if response is not None:
            break

    if response is None:
        raise RuntimeError(f"All Gemini fallback models failed: {last_error}")

    raw_text = (response.text or "").strip()
    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError:
        logger.error("Gemini returned non-JSON text: %s", raw_text[:300])
        raise

    return parsed
