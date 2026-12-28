"""Gemini-powered Top-down macro & supply-chain intelligence analyzer."""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any

import pytz
from google import genai
from google.genai import types

from src.config import get_settings

logger = logging.getLogger(__name__)
BJT = pytz.timezone("Asia/Shanghai")

SYSTEM_INSTRUCTION = """你是一位具备全球视野的顶级宏观与硬科技产业研究员（风格类似“口罩哥研报60秒”：短平快、高信息密度、拒绝废话、直击核心矛盾）。
你的核心能力是【自上而下（Top-down）跨市场传导推演】：
1. 重点盯紧：全球宏观流动性（美联储利率/美债收益率/美元指数/汇率）、海外硬科技与AI算力风向（英伟达/台积电/半导体设备）、存储芯片周期（美光/海力士/TrendForce报价）、加密风险偏好锚（BTC），以及国内重磅政策与主力资金主线。
2. 不纠结单只个股的琐碎涨跌，只抓能引发板块或大盘级别波动的宏观与产业大消息。
3. 严格按 A 股习惯标注情绪：🔴 利好（看多/涨）、🟢 利空（看空/跌）、🟡 中性分化。
4. 每一条核心情报必须严格包含 4 个维度：
   - event_summary: 【事件摘要】一句话说清发生了什么
   - sentiment: 必须是 "🔴 利好"、"🟢 利空" 或 "🟡 中性分化" 之一
   - impact_level: 必须是 "S"（系统性/大级别）、"A"（重要产业/政策级）或 "B"（一般参考）之一
   - transmission_logic: 【传导逻辑】为什么影响产业链（流动性/估值/订单/成本/情绪）
   - affected_sectors: {"us": ["..."], "a_share": ["..."]} 受影响的美股与A股细分板块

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
            "summary": n["summary"][:220],
            "published": n["published"],
        }
        for n in news_items[:45]
    ]

    schema_hint = """
请严格返回如下 JSON 结构：
{
  "report_title": "简短有力的标题（20字以内）",
  "has_alert": true,
  "market_temperature": "偏暖 / 震荡分化 / 偏冷",
  "core_conclusion": "60秒核心结论（100-180字，高密度总结当前全球流动性与主线矛盾）",
  "signals": [
    {
      "event_summary": "一句话事件摘要",
      "sentiment": "🔴 利好",
      "impact_level": "S",
      "transmission_logic": "具体的宏观/产业链传导逻辑",
      "affected_sectors": {
        "us": ["半导体", "AI算力"],
        "a_share": ["光模块", "存储芯片"]
      }
    }
  ],
  "strategy_outlook": "今日/次日操作策略与风险提示（80-150字）"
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
                "sentiment": "🔴 利好",
                "impact_level": "A",
                "transmission_logic": "海外算力资本开支维持高位，直接映射国内光模块、PCB及存储芯片供应链景气度。",
                "affected_sectors": {
                    "us": ["AI算力", "存储芯片"],
                    "a_share": ["光模块(CPO)", "存储芯片", "半导体设备"],
                },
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
        http_options=types.HttpOptions(timeout=60000),
    )
    prompt = _build_prompt(mode, us_market, ashare_market, news_items)

    candidate_models = list(
        dict.fromkeys(
            [
                settings.gemini_model,
                "gemini-3.1-flash-lite",
                "gemini-3.5-flash",
                "gemini-flash-latest",
            ]
        )
    )

    last_error: Exception | None = None
    response = None
    for model_name in candidate_models:
        try:
            logger.info("Calling Gemini model: %s", model_name)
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
            logger.warning("Gemini model %s failed (%s); trying next fallback.", model_name, exc)
            last_error = exc

    if response is None:
        raise RuntimeError(f"All Gemini fallback models failed: {last_error}")

    raw_text = (response.text or "").strip()
    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError:
        logger.error("Gemini returned non-JSON text: %s", raw_text[:300])
        raise

    return parsed
