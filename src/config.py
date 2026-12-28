"""Configuration and constants for the Macro Stock Intelligence System."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DOCS_DIR = BASE_DIR / "docs"
DATA_DIR = DOCS_DIR / "data"
OUTPUT_DIR = BASE_DIR / "output"
STATE_DIR = BASE_DIR / "state"

# Key global & tech-supply-chain tickers (Top-down focus: Nasdaq, AI, Memory, BTC, Liquidity)
US_MARKET_TICKERS: dict[str, str] = {
    "^IXIC": "纳斯达克综合",
    "^GSPC": "标普500",
    "^DJI": "道琼斯",
    "^SOX": "费城半导体指数",
    "NVDA": "英伟达 (AI算力锚)",
    "MU": "美光科技 (存储芯片)",
    "TSM": "台积电 (晶圆代工)",
    "AAPL": "苹果",
    "MSFT": "微软",
    "GC=F": "COMEX黄金 (避险锚)",
    "BTC-USD": "比特币 (风险偏好锚)",
    "^TNX": "10年期美债收益率",
    "DX-Y.NYB": "美元指数 (DXY)",
}

# Overseas & supply-chain RSS feeds
DEFAULT_RSS_FEEDS: list[dict[str, str]] = [
    {"name": "CNBC Top News", "url": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114", "category": "macro"},
    {"name": "CNBC Tech", "url": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=19854910", "category": "tech"},
    {"name": "Yahoo Finance", "url": "https://feeds.finance.yahoo.com/rss/2.0/headline?s=%5EIXIC,NVDA,MU&region=US&lang=en-US", "category": "macro"},
    {"name": "TechCrunch", "url": "https://techcrunch.com/feed/", "category": "tech"},
    {"name": "Semiconductor Engineering", "url": "https://semiengineering.com/feed/", "category": "semiconductor"},
    {"name": "Federal Reserve", "url": "https://www.federalreserve.gov/feeds/press_all.xml", "category": "central_bank"},
]


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY", "").strip())
    gemini_model: str = field(default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip())

    wxpusher_app_token: str = field(default_factory=lambda: os.getenv("WXPUSHER_APP_TOKEN", "").strip())
    wxpusher_uids: list[str] = field(
        default_factory=lambda: [
            u.strip() for u in os.getenv("WXPUSHER_UIDS", "").split(",") if u.strip()
        ]
    )
    wecom_webhook_url: str = field(default_factory=lambda: os.getenv("WECOM_WEBHOOK_URL", "").strip())

    wechat_oa_app_id: str = field(default_factory=lambda: os.getenv("WECHAT_OA_APP_ID", "").strip())
    wechat_oa_app_secret: str = field(default_factory=lambda: os.getenv("WECHAT_OA_APP_SECRET", "").strip())
    wechat_oa_proxy_url: str = field(default_factory=lambda: os.getenv("WECHAT_OA_PROXY_URL", "").strip())
    wechat_oa_thumb_media_id: str = field(default_factory=lambda: os.getenv("WECHAT_OA_THUMB_MEDIA_ID", "").strip())

    dashboard_url: str = field(default_factory=lambda: os.getenv("DASHBOARD_URL", "").strip())
    custom_kol_rss_urls: list[str] = field(
        default_factory=lambda: [
            u.strip() for u in os.getenv("CUSTOM_KOL_RSS_URLS", "").split(",") if u.strip()
        ]
    )


def get_settings() -> Settings:
    return Settings()
