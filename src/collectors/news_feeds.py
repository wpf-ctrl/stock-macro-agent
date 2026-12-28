"""Collect global macro, semiconductor, tech RSS feeds and domestic breaking wires."""

from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timezone
from typing import Any

import feedparser
import requests
from bs4 import BeautifulSoup

from src.config import DEFAULT_RSS_FEEDS, get_settings

logger = logging.getLogger(__name__)


def _clean_html(raw: str) -> str:
    if not raw:
        return ""
    text = BeautifulSoup(raw, "lxml").get_text(" ", strip=True)
    return " ".join(text.split())[:800]


def _make_id(source: str, title: str) -> str:
    return hashlib.sha256(f"{source}:{title}".encode("utf-8")).hexdigest()[:16]


def fetch_rss_news(limit_per_feed: int = 8) -> list[dict[str, Any]]:
    """Fetch news items from configured overseas & KOL RSS feeds."""
    settings = get_settings()
    feeds = list(DEFAULT_RSS_FEEDS)
    for idx, url in enumerate(settings.custom_kol_rss_urls, start=1):
        feeds.append({"name": f"Custom KOL Feed #{idx}", "url": url, "category": "kol"})

    items: list[dict[str, Any]] = []
    headers = {"User-Agent": "Mozilla/5.0 (compatible; StockMacroAgent/1.0)"}

    for feed in feeds:
        try:
            resp = requests.get(feed["url"], headers=headers, timeout=6)
            resp.raise_for_status()
            parsed = feedparser.parse(resp.content)
            for entry in parsed.entries[:limit_per_feed]:
                title = _clean_html(getattr(entry, "title", ""))
                content_list = getattr(entry, "content", None) or []
                full_content = content_list[0].get("value", "") if content_list else ""
                raw_body = full_content or getattr(entry, "summary", "") or getattr(entry, "description", "")
                summary = _clean_html(raw_body)
                link = getattr(entry, "link", "")
                published = getattr(entry, "published", "") or datetime.now(timezone.utc).isoformat()
                if not title:
                    continue
                items.append(
                    {
                        "id": _make_id(feed["name"], title),
                        "source": feed["name"],
                        "category": feed["category"],
                        "title": title,
                        "summary": summary,
                        "link": link,
                        "published": published,
                    }
                )
        except Exception as exc:
            logger.warning("RSS fetch failed for %s: %s", feed["name"], exc)

    return items


def fetch_cls_telegraph(limit: int = 20) -> list[dict[str, Any]]:
    """Fetch WallstreetCN (华尔街见闻) 7x24 global wire with akshare CLS fallback."""
    items: list[dict[str, Any]] = []
    # Primary: WallstreetCN public 7x24 global live wire
    try:
        resp = requests.get(
            "https://api-one-wscn.awtmt.com/apiv1/content/lives",
            params={"channel": "global-channel", "limit": limit},
            headers={"User-Agent": "Mozilla/5.0 (compatible; StockMacroAgent/1.0)"},
            timeout=8,
        )
        resp.raise_for_status()
        live_items = resp.json().get("data", {}).get("items", [])
        for row in live_items[:limit]:
            title = str(row.get("title") or "").strip()
            content = _clean_html(str(row.get("content_text") or row.get("content") or ""))
            display_title = title or content[:80]
            if not display_title:
                continue
            items.append(
                {
                    "id": _make_id("华尔街见闻", display_title),
                    "source": "华尔街见闻7x24",
                    "category": "domestic_wire",
                    "title": display_title,
                    "summary": content[:600],
                    "link": str(row.get("uri") or ""),
                    "published": str(row.get("display_time", "")),
                }
            )
    except Exception as exc:
        logger.warning("WallstreetCN live wire fetch failed: %s", exc)

    if items:
        return items

    # Fallback: akshare CLS telegraph
    try:
        import akshare as ak

        df = ak.stock_info_global_cls(symbol="全部")
        if df is not None and not df.empty:
            for _, row in df.head(limit).iterrows():
                title = str(row.get("标题", "")).strip()
                content = str(row.get("内容", "")).strip()
                display_title = title or content[:80]
                if not display_title:
                    continue
                items.append(
                    {
                        "id": _make_id("财联社电报", display_title),
                        "source": "财联社电报",
                        "category": "domestic_wire",
                        "title": display_title,
                        "summary": content[:600],
                        "link": "",
                        "published": f"{row.get('发布日期', '')} {row.get('发布时间', '')}".strip(),
                    }
                )
    except Exception as exc:
        logger.warning("CLS akshare fallback failed: %s", exc)

    return items


def collect_all_news(limit_per_feed: int = 8, cls_limit: int = 20) -> list[dict[str, Any]]:
    """Combine overseas RSS feeds and domestic CLS breaking wires."""
    rss_items = fetch_rss_news(limit_per_feed=limit_per_feed)
    cls_items = fetch_cls_telegraph(limit=cls_limit)
    return rss_items + cls_items
