"""Push intelligence reports to Personal WeChat via PushPlus, ServerChan, WxPusher, and/or WeCom."""

from __future__ import annotations

import logging
import smtplib
from email.header import Header
from email.mime.text import MIMEText
from email.utils import formataddr

import requests

from src.config import get_settings

logger = logging.getLogger(__name__)


def _normalize_bark_endpoint(raw: str) -> str:
    if raw.startswith("http://") or raw.startswith("https://"):
        base = raw.rstrip("/")
        parts = base.split("/")
        return "/".join(parts[:4]) if len(parts) >= 4 else base
    return f"https://api.day.app/{raw.strip('/')}"


def send_bark(title: str, body: str, url: str = "", is_urgent: bool = False) -> bool:
    """Send iOS native push via Bark to one or more devices (comma/newline separated BARK_URL)."""
    settings = get_settings()
    if not settings.bark_urls:
        logger.info("Bark not configured; skipping.")
        return False

    payload = {
        "title": f"🗼 晨昏守灯人｜{title}"[:80],
        "body": body[:450],
        "group": "晨昏守灯人",
        "level": "timeSensitive" if is_urgent else "active",
    }
    if url:
        payload["url"] = url
        payload["icon"] = f"{url.rstrip('/')}/assets/avatar.jpg"

    success_count = 0
    for idx, raw in enumerate(settings.bark_urls, start=1):
        endpoint = _normalize_bark_endpoint(raw)
        try:
            resp = requests.post(endpoint, json=payload, timeout=15)
            resp.raise_for_status()
            data = resp.json()
            if data.get("code") != 200:
                raise RuntimeError(f"Bark error: {data}")
            success_count += 1
            logger.info("Bark iOS push #%d sent successfully.", idx)
        except Exception as exc:
            logger.error("Bark iOS push #%d failed: %s", idx, exc)

    if success_count == 0:
        raise RuntimeError("All Bark push targets failed.")
    return True


def send_email_html(title: str, html_content: str, fallback_text: str = "") -> bool:
    """Send rich styled HTML report via QQ Email (or custom SMTP) over SSL."""
    settings = get_settings()
    if not settings.smtp_email or not settings.smtp_auth_code:
        logger.info("SMTP email not configured; skipping.")
        return False

    recipients = settings.email_to or [settings.smtp_email]
    body = html_content or f"<pre>{fallback_text}</pre>"
    msg = MIMEText(body, "html", "utf-8")
    msg["Subject"] = Header(f"🗼 晨昏守灯人｜{title}", "utf-8")
    msg["From"] = formataddr((str(Header("晨昏守灯人", "utf-8")), settings.smtp_email))
    msg["To"] = ", ".join(recipients)

    with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=20) as server:
        server.login(settings.smtp_email, settings.smtp_auth_code)
        server.sendmail(settings.smtp_email, recipients, msg.as_string())

    logger.info("HTML email sent successfully to %d recipient(s).", len(recipients))
    return True


def send_pushplus(title: str, markdown_content: str, html_content: str = "") -> bool:
    settings = get_settings()
    if not settings.pushplus_token:
        logger.info("PushPlus not configured; skipping.")
        return False

    use_html = bool(html_content)
    payload = {
        "token": settings.pushplus_token,
        "title": title[:100],
        "content": html_content if use_html else markdown_content,
        "template": "html" if use_html else "markdown",
        "channel": "wechat",
    }
    resp = requests.post(
        "https://www.pushplus.plus/send",
        json=payload,
        timeout=15,
    )
    resp.raise_for_status()
    data = resp.json()
    if data.get("code") != 200:
        raise RuntimeError(f"PushPlus error: {data}")
    logger.info("PushPlus sent successfully to WeChat (template=%s).", payload["template"])
    return True


def send_serverchan(title: str, markdown_content: str) -> bool:
    settings = get_settings()
    if not settings.serverchan_sendkey:
        logger.info("ServerChan not configured; skipping.")
        return False

    resp = requests.post(
        f"https://sctapi.ftqq.com/{settings.serverchan_sendkey}.send",
        data={
            "title": title[:100],
            "desp": markdown_content,
        },
        timeout=15,
    )
    resp.raise_for_status()
    data = resp.json()
    if data.get("code") != 0:
        raise RuntimeError(f"ServerChan error: {data}")
    logger.info("ServerChan sent successfully to WeChat.")
    return True


def send_wxpusher(title: str, markdown_content: str, url: str = "") -> bool:
    settings = get_settings()
    if not settings.wxpusher_app_token or not settings.wxpusher_uids:
        logger.info("WxPusher not configured; skipping.")
        return False

    payload = {
        "appToken": settings.wxpusher_app_token,
        "content": markdown_content,
        "summary": title[:95],
        "contentType": 3,  # 3 = Markdown
        "uids": settings.wxpusher_uids,
    }
    if url:
        payload["url"] = url

    resp = requests.post(
        "https://wxpusher.zjiecode.com/api/send/message",
        json=payload,
        timeout=15,
    )
    resp.raise_for_status()
    data = resp.json()
    if data.get("code") != 1000:
        raise RuntimeError(f"WxPusher error: {data}")
    logger.info("WxPusher sent successfully.")
    return True


def send_wecom_webhook(markdown_content: str) -> bool:
    settings = get_settings()
    if not settings.wecom_webhook_url:
        logger.info("WeCom webhook not configured; skipping.")
        return False

    # WeCom markdown limit is 4096 bytes
    content = markdown_content
    while len(content.encode("utf-8")) > 3950:
        content = content[:-100] + "\n\n...(内容过长已截断，完整版请看看板)"

    resp = requests.post(
        settings.wecom_webhook_url,
        json={"msgtype": "markdown", "markdown": {"content": content}},
        timeout=15,
    )
    resp.raise_for_status()
    data = resp.json()
    if data.get("errcode") != 0:
        raise RuntimeError(f"WeCom webhook error: {data}")
    logger.info("WeCom webhook sent successfully.")
    return True


def notify_personal_wechat(
    title: str,
    markdown_content: str,
    html_content: str = "",
    short_summary: str = "",
    is_urgent: bool = False,
) -> dict[str, bool]:
    settings = get_settings()
    results = {
        "bark": False,
        "email": False,
        "pushplus": False,
        "serverchan": False,
        "wxpusher": False,
        "wecom": False,
    }

    try:
        results["bark"] = send_bark(
            title=title,
            body=short_summary or markdown_content[:300],
            url=settings.dashboard_url,
            is_urgent=is_urgent,
        )
    except Exception as exc:
        logger.error("Bark send failed: %s", exc)

    try:
        results["email"] = send_email_html(title=title, html_content=html_content, fallback_text=markdown_content)
    except Exception as exc:
        logger.error("Email send failed: %s", exc)

    try:
        results["pushplus"] = send_pushplus(title, markdown_content, html_content=html_content)
    except Exception as exc:
        logger.error("PushPlus send failed: %s", exc)

    try:
        results["serverchan"] = send_serverchan(title, markdown_content)
    except Exception as exc:
        logger.error("ServerChan send failed: %s", exc)

    try:
        results["wxpusher"] = send_wxpusher(title, markdown_content, url=settings.dashboard_url)
    except Exception as exc:
        logger.error("WxPusher send failed: %s", exc)

    try:
        results["wecom"] = send_wecom_webhook(markdown_content)
    except Exception as exc:
        logger.error("WeCom send failed: %s", exc)

    return results
