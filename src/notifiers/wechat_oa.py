"""Push daily review HTML to WeChat Official Account Draft Box (with optional fixed-IP proxy)."""

from __future__ import annotations

import logging
from pathlib import Path

import requests

from src.config import OUTPUT_DIR, get_settings

logger = logging.getLogger(__name__)


def save_oa_html_locally(title: str, html_content: str, timestamp_tag: str) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    latest_path = OUTPUT_DIR / "wechat_oa_latest.html"
    archive_path = OUTPUT_DIR / f"wechat_oa_{timestamp_tag}.html"
    full_doc = f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{title}</title></head><body>{html_content}</body></html>"
    latest_path.write_text(full_doc, encoding="utf-8")
    archive_path.write_text(full_doc, encoding="utf-8")
    logger.info("Saved WeChat OA HTML to %s", latest_path)
    return latest_path


def push_to_oa_draft(title: str, digest: str, html_content: str) -> bool:
    """Push article to WeChat Official Account Draft Box via direct API or fixed-IP proxy."""
    settings = get_settings()
    if not settings.wechat_oa_app_id or not settings.wechat_oa_app_secret:
        logger.info("WeChat OA AppID/Secret not configured; skipped API draft push (HTML saved locally).")
        return False

    if not settings.wechat_oa_thumb_media_id:
        logger.warning("WECHAT_OA_THUMB_MEDIA_ID not set; WeChat draft/add requires a cover media_id.")
        return False

    base_api = settings.wechat_oa_proxy_url.rstrip("/") if settings.wechat_oa_proxy_url else "https://api.weixin.qq.com"

    # 1. Fetch access_token
    token_resp = requests.get(
        f"{base_api}/cgi-bin/token",
        params={
            "grant_type": "client_credential",
            "appid": settings.wechat_oa_app_id,
            "secret": settings.wechat_oa_app_secret,
        },
        timeout=15,
    )
    token_resp.raise_for_status()
    token_data = token_resp.json()
    access_token = token_data.get("access_token")
    if not access_token:
        raise RuntimeError(f"Failed to obtain WeChat OA access_token: {token_data}")

    # 2. Add draft
    draft_payload = {
        "articles": [
            {
                "title": title[:64],
                "author": "宏观情报Agent",
                "digest": digest[:120],
                "content": html_content,
                "thumb_media_id": settings.wechat_oa_thumb_media_id,
                "need_open_comment": 0,
                "only_fans_can_comment": 0,
            }
        ]
    }
    draft_resp = requests.post(
        f"{base_api}/cgi-bin/draft/add",
        params={"access_token": access_token},
        json=draft_payload,
        timeout=20,
    )
    draft_resp.raise_for_status()
    draft_data = draft_resp.json()
    if "media_id" not in draft_data:
        raise RuntimeError(f"WeChat OA draft/add failed: {draft_data}")

    logger.info("Successfully pushed draft to WeChat OA. media_id=%s", draft_data["media_id"])
    return True
