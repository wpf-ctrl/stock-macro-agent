"""Push daily review HTML to WeChat Official Account Draft Box (direct or fixed-IP proxy)."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import requests

from src.config import BASE_DIR, OUTPUT_DIR, STATE_DIR, get_settings

logger = logging.getLogger(__name__)

COVER_CACHE_FILE = STATE_DIR / "oa_thumb_media_id.txt"
DEFAULT_COVER_PATH = BASE_DIR / "docs" / "assets" / "avatar.jpg"
MODE_COVERS: dict[str, tuple[Path, Path]] = {
    "morning_us": (
        BASE_DIR / "assets" / "cover_morning.jpg",
        STATE_DIR / "oa_thumb_media_id_morning.txt",
    ),
    "premarket_us": (
        BASE_DIR / "assets" / "cover_morning.jpg",
        STATE_DIR / "oa_thumb_media_id_morning.txt",
    ),
    "afternoon_ashare": (
        BASE_DIR / "assets" / "cover_evening.jpg",
        STATE_DIR / "oa_thumb_media_id_evening.txt",
    ),
}


def _make_session(direct_no_proxy: bool = False) -> requests.Session:
    session = requests.Session()
    if direct_no_proxy:
        # Bypass VPN/system proxy so WeChat sees your stable local domestic IP
        session.trust_env = False
    return session


def save_oa_html_locally(title: str, html_content: str, timestamp_tag: str) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    latest_path = OUTPUT_DIR / "wechat_oa_latest.html"
    archive_path = OUTPUT_DIR / f"wechat_oa_{timestamp_tag}.html"
    full_doc = (
        f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{title}</title></head>"
        f"<body>{html_content}</body></html>"
    )
    latest_path.write_text(full_doc, encoding="utf-8")
    archive_path.write_text(full_doc, encoding="utf-8")
    logger.info("Saved WeChat OA HTML to %s", latest_path)
    return latest_path


def get_oa_access_token(direct_no_proxy: bool = False) -> tuple[str, str]:
    """Return (base_api, access_token) for WeChat Official Account."""
    settings = get_settings()
    if not settings.wechat_oa_app_id or not settings.wechat_oa_app_secret:
        raise RuntimeError("请先在 .env 中配置 WECHAT_OA_APP_ID 和 WECHAT_OA_APP_SECRET")

    base_api = (
        settings.wechat_oa_proxy_url.rstrip("/")
        if (settings.wechat_oa_proxy_url and not direct_no_proxy)
        else "https://api.weixin.qq.com"
    )
    session = _make_session(direct_no_proxy=direct_no_proxy)
    resp = session.get(
        f"{base_api}/cgi-bin/token",
        params={
            "grant_type": "client_credential",
            "appid": settings.wechat_oa_app_id,
            "secret": settings.wechat_oa_app_secret,
        },
        timeout=15,
    )
    resp.raise_for_status()
    data = resp.json()
    token = data.get("access_token")
    if not token:
        raise RuntimeError(f"获取微信 access_token 失败: {data}")
    return base_api, token


def ensure_cover_media_id(
    base_api: str,
    access_token: str,
    cover_path: Path = DEFAULT_COVER_PATH,
    direct_no_proxy: bool = False,
    mode: str = "",
) -> str:
    """Return configured/cached thumb_media_id, or auto-upload mode/default cover as permanent cover."""
    settings = get_settings()
    if settings.wechat_oa_thumb_media_id:
        return settings.wechat_oa_thumb_media_id

    cache_file = COVER_CACHE_FILE
    if mode in MODE_COVERS and MODE_COVERS[mode][0].exists():
        cover_path, cache_file = MODE_COVERS[mode]

    if cache_file.exists():
        cached = cache_file.read_text(encoding="utf-8").strip()
        if cached:
            return cached

    if not cover_path.exists():
        raise RuntimeError(f"未找到默认封面图文件: {cover_path}")

    session = _make_session(direct_no_proxy=direct_no_proxy)
    with cover_path.open("rb") as f:
        resp = session.post(
            f"{base_api}/cgi-bin/material/add_material",
            params={"access_token": access_token, "type": "image"},
            files={"media": (cover_path.name, f, "image/jpeg")},
            timeout=25,
        )
    resp.raise_for_status()
    data = resp.json()
    media_id = data.get("media_id")
    if not media_id:
        raise RuntimeError(f"自动上传公众号封面图失败: {data}")

    STATE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(media_id, encoding="utf-8")
    logger.info("Uploaded cover image (%s) to WeChat OA material library: media_id=%s", cover_path.name, media_id)
    return media_id


def _truncate_utf8_bytes(text: str, max_bytes: int) -> str:
    """Truncate text cleanly so its UTF-8 byte length does not exceed max_bytes."""
    raw = text.strip()
    if len(raw.encode("utf-8")) <= max_bytes:
        return raw
    trimmed = raw
    while trimmed and len((trimmed + "…").encode("utf-8")) > max_bytes:
        trimmed = trimmed[:-1]
    return (trimmed + "…") if trimmed else ""


def push_to_oa_draft(
    title: str,
    digest: str,
    html_content: str,
    direct_no_proxy: bool = False,
    auto_upload_cover: bool = False,
    mode: str = "",
) -> str | bool:
    """Push article to WeChat Official Account Draft Box."""
    settings = get_settings()
    if not settings.wechat_oa_app_id or not settings.wechat_oa_app_secret:
        logger.info("WeChat OA AppID/Secret not configured; skipped API draft push (HTML saved locally).")
        return False

    base_api, access_token = get_oa_access_token(direct_no_proxy=direct_no_proxy)

    if auto_upload_cover:
        thumb_media_id = ensure_cover_media_id(
            base_api, access_token, direct_no_proxy=direct_no_proxy, mode=mode
        )
    else:
        thumb_media_id = settings.wechat_oa_thumb_media_id
        cache_file = MODE_COVERS[mode][1] if mode in MODE_COVERS else COVER_CACHE_FILE
        if not thumb_media_id and cache_file.exists():
            thumb_media_id = cache_file.read_text(encoding="utf-8").strip()
        if not thumb_media_id and COVER_CACHE_FILE.exists():
            thumb_media_id = COVER_CACHE_FILE.read_text(encoding="utf-8").strip()
        if not thumb_media_id:
            logger.warning("WECHAT_OA_THUMB_MEDIA_ID not set; WeChat draft/add requires a cover media_id.")
            return False

    session = _make_session(direct_no_proxy=direct_no_proxy)
    draft_payload = {
        "articles": [
            {
                "title": _truncate_utf8_bytes(title, 60),
                "author": "晨昏守灯人",
                "digest": _truncate_utf8_bytes(digest, 114),
                "content": html_content,
                "thumb_media_id": thumb_media_id,
                "need_open_comment": 0,
                "only_fans_can_comment": 0,
            }
        ]
    }
    draft_resp = session.post(
        f"{base_api}/cgi-bin/draft/add",
        params={"access_token": access_token},
        data=json.dumps(draft_payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        timeout=20,
    )
    draft_resp.raise_for_status()
    draft_data = draft_resp.json()
    media_id = draft_data.get("media_id")
    if not media_id:
        raise RuntimeError(f"写入公众号草稿箱失败: {draft_data}")

    logger.info("Successfully pushed draft to WeChat OA. media_id=%s", media_id)
    return media_id
