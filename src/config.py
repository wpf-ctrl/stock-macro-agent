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

# X (Twitter) KOL handles to track via public RSS mirrors
DEFAULT_KOL_X_HANDLES: list[str] = ["KZG6886"]

# Overseas, Wall St research, supply-chain & Google News topical RSS feeds
DEFAULT_RSS_FEEDS: list[dict[str, str]] = [
    {"name": "CNBC Top News", "url": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114", "category": "macro"},
    {"name": "CNBC Tech", "url": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=19854910", "category": "tech"},
    {"name": "Yahoo Finance", "url": "https://feeds.finance.yahoo.com/rss/2.0/headline?s=%5EIXIC,NVDA,MU&region=US&lang=en-US", "category": "macro"},
    {"name": "TechCrunch", "url": "https://techcrunch.com/feed/", "category": "tech"},
    {"name": "Semiconductor Engineering", "url": "https://semiengineering.com/feed/", "category": "semiconductor"},
    {"name": "Federal Reserve", "url": "https://www.federalreserve.gov/feeds/press_all.xml", "category": "central_bank"},
    {
        "name": "Google News · 华尔街大行研报",
        "url": "https://news.google.com/rss/search?q=(%22Goldman+Sachs%22+OR+%22Morgan+Stanley%22+OR+%22JPMorgan%22)+(stocks+OR+semiconductor+OR+AI+OR+Fed)+when:2d&hl=en-US&gl=US&ceid=US:en",
        "category": "research",
    },
    {
        "name": "Google News · 存储芯片与AI算力链",
        "url": "https://news.google.com/rss/search?q=(TrendForce+OR+HBM+OR+DRAM+OR+NAND+OR+%22SK+Hynix%22+OR+Micron+OR+TSMC+OR+NVIDIA)+when:2d&hl=en-US&gl=US&ceid=US:en",
        "category": "semiconductor",
    },
    {
        "name": "Google News · 中文宏观与半导体热词",
        "url": "https://news.google.com/rss/search?q=(%22%E5%8F%A3%E7%BD%A9%E5%93%A5%22+OR+%22%E5%AD%98%E5%82%A8%E8%8A%AF%E7%89%87%22+OR+%22%E7%BE%8E%E8%81%94%E5%82%A8%22+OR+%22%E8%8A%AF%E7%89%87%E5%87%BA%E5%8F%A3%E7%AE%A1%E5%88%B6%22)+when:2d&hl=zh-CN&gl=CN&ceid=CN:zh-Hans",
        "category": "macro_cn",
    },
]


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY", "").strip())
    gemini_model: str = field(default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip())

    pushplus_token: str = field(default_factory=lambda: os.getenv("PUSHPLUS_TOKEN", "").strip())
    serverchan_sendkey: str = field(default_factory=lambda: os.getenv("SERVERCHAN_SENDKEY", "").strip())
    bark_urls: list[str] = field(
        default_factory=lambda: [
            u.strip()
            for u in os.getenv("BARK_URL", "").replace("\n", ",").split(",")
            if u.strip()
        ]
    )
    smtp_email: str = field(default_factory=lambda: os.getenv("SMTP_EMAIL", "").strip())
    smtp_auth_code: str = field(default_factory=lambda: os.getenv("SMTP_AUTH_CODE", "").strip())
    smtp_host: str = field(default_factory=lambda: os.getenv("SMTP_HOST", "smtp.qq.com").strip())
    smtp_port: int = field(default_factory=lambda: int(os.getenv("SMTP_PORT", "465").strip() or "465"))
    email_to: list[str] = field(
        default_factory=lambda: [
            e.strip()
            for e in os.getenv("EMAIL_TO", "").replace("\n", ",").split(",")
            if e.strip()
        ]
    )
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
    twexapi_key: str = field(default_factory=lambda: os.getenv("TWEXAPI_KEY", "").strip())
    x_bearer_token: str = field(default_factory=lambda: os.getenv("X_BEARER_TOKEN", "").strip())
    kol_x_handles: list[str] = field(
        default_factory=lambda: [
            h.strip().lstrip("@")
            for h in os.getenv("KOL_X_HANDLES", ",".join(DEFAULT_KOL_X_HANDLES)).split(",")
            if h.strip()
        ]
    )
    custom_kol_rss_urls: list[str] = field(
        default_factory=lambda: [
            u.strip() for u in os.getenv("CUSTOM_KOL_RSS_URLS", "").split(",") if u.strip()
        ]
    )


def get_settings() -> Settings:
    return Settings()
