"""Collect global macro, semiconductor, tech RSS feeds and domestic breaking wires."""

from __future__ import annotations

import hashlib
import json
import logging
import re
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


def _fetch_x_via_official_api(handle: str, bearer_token: str, limit: int) -> list[dict[str, Any]]:
    headers = {"Authorization": f"Bearer {bearer_token}"}
    user_resp = requests.get(
        f"https://api.x.com/2/users/by/username/{handle}",
        headers=headers,
        timeout=8,
    )
    user_resp.raise_for_status()
    user_id = user_resp.json().get("data", {}).get("id")
    if not user_id:
        return []

    tw_resp = requests.get(
        f"https://api.x.com/2/users/{user_id}/tweets",
        headers=headers,
        params={
            "max_results": max(5, min(limit, 20)),
            "tweet.fields": "created_at,text",
            "exclude": "replies",
        },
        timeout=8,
    )
    tw_resp.raise_for_status()
    items: list[dict[str, Any]] = []
    for tw in tw_resp.json().get("data", [])[:limit]:
        text = " ".join(str(tw.get("text", "")).split())
        if not text:
            continue
        tw_id = tw.get("id", "")
        items.append(
            {
                "id": _make_id(f"X@{handle}", tw_id or text[:80]),
                "source": f"X @{handle} (核心KOL一手推文)",
                "category": "kol",
                "title": text[:80],
                "summary": text[:800],
                "link": f"https://x.com/{handle}/status/{tw_id}" if tw_id else f"https://x.com/{handle}",
                "published": str(tw.get("created_at", "")),
            }
        )
    return items


def _fetch_x_via_twexapi(handle: str, api_key: str, limit: int) -> list[dict[str, Any]]:
    """Fetch latest tweets for an X handle via TwexAPI timeline endpoint."""
    resp = requests.post(
        f"https://api.twexapi.io/twitter/{handle}/timeline/page",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={},
        timeout=12,
    )
    resp.raise_for_status()
    payload = resp.json()
    tweets = payload.get("data") or []
    items: list[dict[str, Any]] = []
    for tw in tweets[:limit]:
        raw_text = str(tw.get("full_text") or tw.get("text") or "").strip()
        text = " ".join(raw_text.split())
        if not text:
            continue
        tw_id = str(tw.get("tweet_id") or tw.get("id") or "")
        items.append(
            {
                "id": _make_id(f"X@{handle}", tw_id or text[:80]),
                "source": f"X @{handle} (核心KOL一手推文)",
                "category": "kol",
                "title": text[:80],
                "summary": text[:800],
                "link": f"https://x.com/{handle}/status/{tw_id}" if tw_id else f"https://x.com/{handle}",
                "published": str(tw.get("created_at") or ""),
            }
        )
    return items


def _fetch_x_via_syndication(handle: str, limit: int) -> list[dict[str, Any]]:
    """Parse public X timeline embed JSON (__NEXT_DATA__) when not rate-limited."""
    resp = requests.get(
        f"https://syndication.twitter.com/srv/timeline-profile/screen-name/{handle}",
        headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"},
        timeout=8,
    )
    resp.raise_for_status()
    match = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', resp.text, re.S)
    if not match:
        return []
    payload = json.loads(match.group(1))
    entries = (
        payload.get("props", {})
        .get("pageProps", {})
        .get("timeline", {})
        .get("entries", [])
    )
    items: list[dict[str, Any]] = []
    for entry in entries:
        tw = entry.get("content", {}).get("tweet", {})
        text = " ".join(str(tw.get("full_text") or tw.get("text") or "").split())
        if not text:
            continue
        tw_id = str(tw.get("id_str") or tw.get("id") or "")
        items.append(
            {
                "id": _make_id(f"X@{handle}", tw_id or text[:80]),
                "source": f"X @{handle} (核心KOL一手推文)",
                "category": "kol",
                "title": text[:80],
                "summary": text[:800],
                "link": f"https://x.com/{handle}/status/{tw_id}" if tw_id else f"https://x.com/{handle}",
                "published": str(tw.get("created_at", "")),
            }
        )
        if len(items) >= limit:
            break
    return items


def fetch_kol_x_feeds(limit_per_handle: int = 8) -> list[dict[str, Any]]:
    """Fetch X/Twitter KOL updates (e.g. @KZG6886) with 4-tier fallback:
    1) TwexAPI (TWEXAPI_KEY)
    2) Official X API v2 (X_BEARER_TOKEN)
    3) X Syndication embed JSON
    4) Public RSS mirrors
    """
    settings = get_settings()
    items: list[dict[str, Any]] = []
    headers = {"User-Agent": "Mozilla/5.0 (compatible; StockMacroAgent/1.0)"}

    for handle in settings.kol_x_handles:
        handle_items: list[dict[str, Any]] = []

        # Tier 1: TwexAPI
        if settings.twexapi_key:
            try:
                handle_items = _fetch_x_via_twexapi(handle, settings.twexapi_key, limit_per_handle)
                if handle_items:
                    logger.info("Fetched %d posts for X @%s via TwexAPI", len(handle_items), handle)
            except Exception as exc:
                logger.warning("TwexAPI failed for @%s: %s", handle, exc)

        # Tier 2: Official X API v2
        if not handle_items and settings.x_bearer_token:
            try:
                handle_items = _fetch_x_via_official_api(handle, settings.x_bearer_token, limit_per_handle)
                if handle_items:
                    logger.info("Fetched %d posts for X @%s via Official X API v2", len(handle_items), handle)
            except Exception as exc:
                logger.warning("Official X API v2 failed for @%s: %s", handle, exc)

        # Tier 3: X Syndication embed JSON
        if not handle_items:
            try:
                handle_items = _fetch_x_via_syndication(handle, limit_per_handle)
                if handle_items:
                    logger.info("Fetched %d posts for X @%s via X Syndication", len(handle_items), handle)
            except Exception as exc:
                logger.debug("X Syndication failed for @%s: %s", handle, exc)

        # Tier 4: Public RSS mirrors
        if not handle_items:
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
                        handle_items.append(
                            {
                                "id": _make_id(f"X@{handle}", title or summary[:80]),
                                "source": f"X @{handle} (核心KOL一手推文)",
                                "category": "kol",
                                "title": title or summary[:80],
                                "summary": summary or title,
                                "link": link,
                                "published": published,
                            }
                        )
                    if handle_items:
                        logger.info("Fetched %d posts for X @%s via %s", len(handle_items), handle, url)
                        break
                except Exception as exc:
                    logger.debug("X mirror %s failed for @%s: %s", url, handle, exc)

        if not handle_items:
            logger.warning(
                "Could not fetch live tweets for X @%s via anonymous mirrors. "
                "Configure TWEXAPI_KEY, X_BEARER_TOKEN, or CUSTOM_KOL_RSS_URLS for guaranteed delivery.",
                handle,
            )
        items.extend(handle_items)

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
