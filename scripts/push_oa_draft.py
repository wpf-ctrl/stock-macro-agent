#!/usr/bin/env python3
"""Pull latest cloud report and push to WeChat Official Account Draft Box (Mac & Aliyun server)."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import requests

# Ensure project root is on sys.path when executed directly
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DATA_DIR, STATE_DIR, get_settings
from src.notifiers.wechat_oa import push_to_oa_draft
from src.renderers.formatter import format_wechat_oa_html

DEFAULT_PAGES_JSON = "https://wpf-ctrl.github.io/stock-macro-agent/data/latest.json"
JSDELIVR_FALLBACK_JSON = "https://cdn.jsdelivr.net/gh/wpf-ctrl/stock-macro-agent@main/docs/data/latest.json"
LAST_PUSHED_FILE = STATE_DIR / "last_pushed_report_id.txt"


def _get_local_domestic_ip() -> str:
    """Detect real domestic IPv4 (bypassing VPN proxy) for WeChat IP whitelist reference."""
    session = requests.Session()
    session.trust_env = False
    for url in ("http://4.ipw.cn", "http://myip.ipip.net/s", "http://ifconfig.me/ip"):
        try:
            resp = session.get(url, headers={"User-Agent": "curl/8.0"}, timeout=5)
            if resp.ok and resp.text.strip():
                return resp.text.strip()
        except Exception:
            continue
    return "未知"


def _fetch_latest_report() -> dict:
    settings = get_settings()
    base_url = settings.dashboard_url.rstrip("/") if settings.dashboard_url else ""
    primary_url = f"{base_url}/data/latest.json" if base_url.startswith("https://") else DEFAULT_PAGES_JSON
    ts = int(time.time())
    candidate_urls = [
        f"{primary_url}?t={ts}",
        f"{JSDELIVR_FALLBACK_JSON}?t={ts}",
    ]

    for url in candidate_urls:
        print(f"📡 正在拉取最新云端报告：{url.split('?')[0]}")
        for proxies in (None, {"http": "http://127.0.0.1:7897", "https": "http://127.0.0.1:7897"}):
            try:
                resp = requests.get(url, timeout=12, proxies=proxies)
                if resp.ok:
                    data = resp.json()
                    print(f"✅ 已拉取云端最新报告（ID：{data.get('id', '未知')}，生成时间：{data.get('generated_at', '未知')}）")
                    return data
            except Exception:
                continue

    local_file = DATA_DIR / "latest.json"
    if local_file.exists():
        print(f"⚠️ 云端拉取失败，回退使用本地数据：{local_file}")
        return json.loads(local_file.read_text(encoding="utf-8"))

    raise RuntimeError("未能获取最新报告数据，请检查网络连接。")


def main() -> None:
    parser = argparse.ArgumentParser(description="Push latest report to WeChat OA Draft Box")
    parser.add_argument("--force", action="store_true", help="Push even if this report ID was already pushed")
    args = parser.parse_args()

    print("=" * 56)
    print("🗼 晨昏守灯人 · 微信公众号草稿箱自动推送")
    print("=" * 56)

    ip = _get_local_domestic_ip()
    print(f"🌐 当前直连公网 IP：{ip}")

    settings = get_settings()
    if not settings.wechat_oa_app_id or not settings.wechat_oa_app_secret:
        print("❌ 尚未在项目根目录 .env 中配置公众号密钥！")
        sys.exit(1)

    record = _fetch_latest_report()
    report_id = str(record.get("id") or record.get("generated_at") or "").strip()

    if not args.force and report_id and LAST_PUSHED_FILE.exists():
        last_id = LAST_PUSHED_FILE.read_text(encoding="utf-8").strip()
        if last_id == report_id:
            print(f"⏭️ 报告 {report_id} 已推送过草稿箱，自动跳过（如需强制重推请加 --force）。")
            return

    analysis = record.get("analysis", {})
    us_market = record.get("us_market", [])
    ashare_market = record.get("ashare_market", {})

    title = analysis.get("report_title", "晨昏守灯人 · 宏观与产业复盘")
    digest = analysis.get("core_conclusion", "")[:110]
    html_content = format_wechat_oa_html(analysis, us_market, ashare_market)

    print(f"\n📝 准备推送文章：《{title}》")
    print("🚀 正在直连微信公众平台（自动上传/复用灯塔封面图并写入草稿箱）...")

    try:
        media_id = push_to_oa_draft(
            title=title,
            digest=digest,
            html_content=html_content,
            direct_no_proxy=True,
            auto_upload_cover=True,
            mode=str(record.get("mode", "")).strip(),
        )
        if report_id:
            STATE_DIR.mkdir(parents=True, exist_ok=True)
            LAST_PUSHED_FILE.write_text(report_id, encoding="utf-8")
        print("\n🎉 推送成功！已写入你的微信公众号草稿箱！")
        print(f"   草稿 media_id: {media_id}")
        print("📱 现在打开手机「订阅号助手」App -> 草稿箱 -> 点一下「发表」即可！")
    except Exception as exc:
        print(f"\n❌ 推送失败：{exc}")
        if "40164" in str(exc):
            print(f"👉 解决办法：打开 https://mp.weixin.qq.com -> 设置与开发 -> 基本配置 -> IP白名单，把 {ip} 加进去保存即可！")
        sys.exit(1)


if __name__ == "__main__":
    main()
