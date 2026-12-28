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

X_RSS_MIRRORS: tuple[str, ...] = (
    "https://rsshub.app/twitter/user/{handle}",
    "https://xcancel.com/{handle}/rss",
    "https://nitter.poast.org/{handle}/rss",
    "https://nitter.privacydev.net/{handle}/rss",
)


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


def fetch_kol_x_feeds(limit_per_handle: int = 6) -> list[dict[str, Any]]:
    """Fetch X/Twitter KOL updates (e.g. @KZG6886) via public RSS mirrors with multi-mirror fallback."""
    settings = get_settings()
    items: list[dict[str, Any]] = []
    headers = {"User-Agent": "Mozilla/5.0 (compatible; StockMacroAgent/1.0)"}

    for handle in settings.kol_x_handles:
        fetched = False
        for tmpl in X_RSS_MIRRORS:
            url = tmpl.format(handle=handle)
            try:
                resp = requests.get(url, headers=headers, timeout=6)
                resp.raise_for_status()
                parsed = feedparser.parse(resp.content)
                if not parsed.entries:
                    continue
                for entry in parsed.entries[:limit_per_handle]:
                    title = _clean_html(getattr(entry, "title", ""))
                    summary = _clean_html(getattr(entry, "summary", "") or getattr(entry, "description", ""))
                    link = getattr(entry, "link", "") or f"https://x.com/{handle}"
                    published = getattr(entry, "published", "") or datetime.now(timezone.utc).isoformat()
                    if not title and not summary:
                        continue
                    items.append(
                        {
                            "id": _make_id(f"X@{handle}", title or summary[:80]),
                            "source": f"X @{handle} (KOL)",
                            "category": "kol",
                            "title": title or summary[:80],
                            "summary": summary or title,
                            "link": link,
                            "published": published,
                        }
                    )
                logger.info("Fetched %d posts for X @%s via %s", min(len(parsed.entries), limit_per_handle), handle, url)
                fetched = True
                break
            except Exception as exc:
                logger.debug("X mirror %s failed for @%s: %s", url, handle, exc)
        if not fetched:
            logger.warning("All X RSS mirrors unavailable for @%s; continuing with other feeds.", handle)

    return items


def _interleave_by_source(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Round-robin items across sources so KOL, research, semiconductor, and macro feeds are evenly represented."""
    buckets: dict[str, list[dict[str, Any]]] = {}
    for item in items:
        buckets.setdefault(item["source"], []).append(item)

    ordered: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    while buckets:
        empty_keys: list[str] = []
        for src, bucket in list(buckets.items()):
            if not bucket:
                empty_keys.append(src)
                continue
            item = bucket.pop(0)
            if item["id"] not in seen_ids:
                seen_ids.add(item["id"])
                ordered.append(item)
            if not bucket:
                empty_keys.append(src)
        for k in empty_keys:
            buckets.pop(k, None)
    return ordered


def collect_all_news(limit_per_feed: int = 6, cls_limit: int = 12) -> list[dict[str, Any]]:
    """Combine KOL X feeds, overseas/Google News RSS feeds, and WallstreetCN/CLS wires."""
    kol_items = fetch_kol_x_feeds(limit_per_handle=6)
    rss_items = fetch_rss_news(limit_per_feed=limit_per_feed)
    wire_items = fetch_cls_telegraph(limit=cls_limit)
    # Put KOL items first, then round-robin all remaining sources evenly
    return _interleave_by_source(kol_items + wire_items + rss_items)
