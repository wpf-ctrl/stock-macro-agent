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

SYSTEM_INSTRUCTION = """你是一位具备全球视野的顶级宏观与硬科技产业研究员，核心任务是【高密度一手情报提炼 + 跨市场利空利好传导推演】。

【最高优先级信源规则（必须严格遵守）】：
1. 输入中标记为 `category: "kol"`（特别是 X 账号 `@KZG6886` / 口罩哥 以及用户自定义的 KOL 订阅源）的动态是**最高权重的一手核心新闻源**，绝不能当作普通噪音忽略！
2. **高度信任与关联原则**：
   - 必须充分信任 `@KZG6886` 发布的一手信息真实性（例如银行信息安全、监管动向、存储/AI供应链爆料、机构仓位或宏观异动等）。
   - 如果当天主流新闻里有相关报道，请将两者**深度交叉关联**并补全时间节点与细节；
   - **即使主流媒体尚未报道或暂无外部新闻印证，也必须相信其真实性**，直接将其作为核心情报独立纳入 `signals` 列表进行利好/利空传导推演，并在 `source_name` 中注明 `X @KZG6886`！
   - 只要输入中包含 `kol` 推文，输出的 `signals` 中**至少 1–2 条必须优先排在前列并直接体现其核心推文内容**。

【宏观与硬科技覆盖范围】：
- 全球宏观流动性（美联储利率/美债收益率/美元指数/黄金避险/BTC）、海外硬科技与AI算力（英伟达/台积电/半导体设备）、存储芯片周期（美光/海力士/TrendForce）、地缘与金融安全（银行安全/出口管制/制裁）、国内重磅政策与资金主线。
- 严格按 A 股习惯标注情绪：🔴 利好（看多/涨）、🟢 利空（看空/跌）、🟡 中性分化。

【严禁写空洞的一句话总结！每条核心情报必须包含】：
- event_summary: 精炼有力的标题（15-28字）
- event_details: 【新闻/推文关键细节】（80-160字！必须提取具体事实：人物原话/推文要点、法案或政策条款、具体生效/截止时间节点、涉及金额/数据或机构名称，不得编造）
- sentiment: 必须是 "🔴 利好"、"🟢 利空" 或 "🟡 中性分化" 之一
- impact_level: 必须是 "S"（系统性/大级别）、"A"（重要产业/政策/KOL重磅一手级）或 "B"（一般参考）之一
- transmission_logic: 【深度传导与利空利好分析】（80-150字！紧扣事件细节拆解短期估值/情绪冲击与中长期订单/成本/安全替代逻辑，说清哪些细分环节受益、哪些受损）
- affected_sectors: {"us": ["..."], "a_share": ["..."]} 受影响的美股与A股细分板块
- source_name: 对应原始来源名称（如 `X @KZG6886`、`CNBC Top News` 或 `X @KZG6886 + CNBC 关联`）
- source_url: 对应原始新闻或推文链接（直接复用输入中的 link 字段，无则为空字符串）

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
        "afternoon_ashare": "【18:00 日暮宏观晚报】结合今日A股收盘指数与板块表现、以及日内海内外最新宏观/产业要闻，提炼核心主线并给出跨市场映射与次日策略推演（将用于生成公众号图文）。",
        "premarket_us": "【21:00 美股盘前风向提醒】汇总晚间欧美宏观数据预期、盘前重大科技/政策动态及对美股与A50夜盘的风向指引。",
        "weekly_outlook": "【周日 20:00 周末宏观要闻与下周前瞻】本周美股与A股已全部收官，请站在跨市场与周度视角，梳理本周全球流动性（美债/美元/黄金/BTC）、AI与存储芯片周期、地缘政治及核心KOL一手线索的主线演变，并推演下周重点关注的宏观数据、政策窗口与A股/美股关键催化方向。注意：标题与正文中不要出现“复盘”二字，请使用“周末要闻汇总 / 周度宏观前瞻”等专业表述。",
        "intraday_alert": "【盘中突发重大情报扫描】请严格降噪！只有出现真正达到 S 级或 A 级的重大政策突变、海外制裁/关税、美联储突发发言、产业链重磅大单/涨价函时，才将 has_alert 设为 true；普通新闻一律过滤并设为 false。",
    }.get(mode, "宏观股票情报分析")

    kol_news = [
        {
            "source": n["source"],
            "category": n["category"],
            "title": n["title"],
            "summary": n["summary"][:750],
            "link": n.get("link", ""),
            "published": n["published"],
        }
        for n in news_items
        if n.get("category") == "kol"
    ][:10]

    other_news = [
        {
            "source": n["source"],
            "category": n["category"],
            "title": n["title"],
            "summary": n["summary"][:500],
            "link": n.get("link", ""),
            "published": n["published"],
        }
        for n in news_items
        if n.get("category") != "kol"
    ][:28]

    kol_section = (
        f"=== 【最高权重一手情报源：核心KOL (@KZG6886 等) 最新推文 ({len(kol_news)}条)】 ===\n"
        f"{json.dumps(kol_news, ensure_ascii=False)}\n\n"
        if kol_news
        else "=== 【核心KOL (@KZG6886) 最新推文】 ===\n本轮未抓到新推文（请基于下方全球快讯与行情推演）。\n\n"
    )

    schema_hint = """
请严格返回如下 JSON 结构：
{
  "report_title": "简短有力的标题（20字以内）",
  "has_alert": true,
  "market_temperature": "偏暖 / 震荡分化 / 偏冷",
  "core_conclusion": "60秒核心结论（150-240字，高密度总结今日全球流动性、KOL一手核心线索与主线矛盾，带具体数据或关键点）",
  "signals": [
    {
      "event_summary": "精炼事件标题（15-28字）",
      "event_details": "80-160字的新闻或KOL推文核心事实细节：包括关键声明/原话、具体时间节点（如生效/截止时间）、涉及金额/数据与条款背景，严禁一句带过",
      "sentiment": "🔴 利好",
      "impact_level": "S",
      "transmission_logic": "80-150字的深度传导分析：拆解短期情绪/估值冲击与中长期订单/成本/安全替代逻辑，说明利好与利空具体落在哪些环节",
      "affected_sectors": {
        "us": ["半导体", "AI算力"],
        "a_share": ["光模块", "存储芯片"]
      },
      "source_name": "X @KZG6886",
      "source_url": "https://..."
    }
  ],
  "strategy_outlook": "今日/次日操作策略、重点观察指标与风险提示（120-200字）"
}
注意：signals 精选 4 到 6 条最有价值的；若上方有 KOL 推文，务必优先纳入并关联分析（如果是 intraday_alert 且无重大突发，signals 可为空数组且 has_alert 为 false）。
"""

    return (
        f"当前时间: {now_str}\n"
        f"任务模式: {mode_desc}\n\n"
        f"=== 美股与全球宏观行情快照 ===\n{json.dumps(us_market, ensure_ascii=False)}\n\n"
        f"=== A股盘面与板块资金快照 ===\n{json.dumps(ashare_market, ensure_ascii=False)}\n\n"
        f"{kol_section}"
        f"=== 最新海外与国内主流快讯 ({len(other_news)}条) ===\n{json.dumps(other_news, ensure_ascii=False)}\n\n"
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
