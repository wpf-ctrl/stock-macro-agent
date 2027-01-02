"""CLI entrypoint for the Macro Stock Intelligence System."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
from datetime import datetime
from typing import Any

import pytz

from src.analyzer.gemini_engine import analyze_intelligence
from src.collectors.ashare_market import fetch_ashare_snapshot
from src.collectors.news_feeds import collect_all_news
from src.collectors.us_market import fetch_us_market_snapshot
from src.config import STATE_DIR
from src.notifiers.personal_wechat import notify_personal_wechat
from src.notifiers.wechat_oa import push_to_oa_draft, save_oa_html_locally
from src.renderers.dashboard import update_dashboard_data
from src.renderers.formatter import (
    format_personal_wechat_markdown,
    format_wechat_oa_html,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)
BJT = pytz.timezone("Asia/Shanghai")


def _filter_unseen_alerts(news_items: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], set[str]]:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    state_file = STATE_DIR / "seen_alerts.json"
    seen: set[str] = set()
    if state_file.exists():
        try:
            seen = set(json.loads(state_file.read_text(encoding="utf-8")))
        except Exception:
            seen = set()

    unseen = [item for item in news_items if item["id"] not in seen]
    return unseen, seen


def _save_seen_alerts(seen: set[str], new_items: list[dict[str, Any]]) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    state_file = STATE_DIR / "seen_alerts.json"
    updated = list(seen.union(item["id"] for item in new_items))[-500:]
    state_file.write_text(json.dumps(updated, ensure_ascii=False, indent=2), encoding="utf-8")


def run_pipeline(mode: str, dry_run: bool = False, skip_push: bool = False) -> None:
    logger.info("Starting Macro Stock Intelligence pipeline: mode=%s dry_run=%s", mode, dry_run)

    us_market = fetch_us_market_snapshot()
    ashare_market = (
        fetch_ashare_snapshot()
        if mode in {"afternoon_ashare", "intraday_alert", "weekly_outlook"}
        else {"indices": [], "top_sectors": [], "bottom_sectors": []}
    )
    news_items = collect_all_news()

    seen_ids: set[str] = set()
    if mode == "intraday_alert":
        news_items, seen_ids = _filter_unseen_alerts(news_items)
        if not news_items:
            logger.info("No unseen breaking news for intraday_alert; exiting cleanly.")
            return

    analysis = analyze_intelligence(
        mode=mode,
        us_market=us_market,
        ashare_market=ashare_market,
        news_items=news_items,
        dry_run=dry_run,
    )

    if mode == "intraday_alert":
        _save_seen_alerts(seen_ids, news_items)
        if not analysis.get("has_alert", False):
            logger.info("Gemini filtered out noise (has_alert=false); no push triggered.")
            return

    title = analysis.get("report_title", f"宏观情报 ({mode})")
    md_msg = format_personal_wechat_markdown(mode, analysis, us_market, ashare_market)
    oa_html = format_wechat_oa_html(analysis, us_market, ashare_market)
    timestamp_tag = datetime.now(BJT).strftime("%Y%m%d_%H%M")

    # Always update interactive dashboard data
    update_dashboard_data(
        mode=mode,
        analysis=analysis,
        us_market=us_market,
        ashare_market=ashare_market,
        news_count=len(news_items),
    )

    # Save WeChat OA HTML for afternoon review, morning report, or weekly outlook
    if mode in {"afternoon_ashare", "morning_us", "weekly_outlook"}:
        save_oa_html_locally(title, oa_html, timestamp_tag)
        if mode in {"afternoon_ashare", "weekly_outlook"} and not skip_push and not dry_run:
            try:
                push_to_oa_draft(
                    title=title,
                    digest=analysis.get("core_conclusion", "")[:100],
                    html_content=oa_html,
                    mode=mode,
                )
            except Exception as exc:
                logger.error("WeChat OA draft push failed: %s", exc)

    # Push to personal channels (Bark iOS native, PushPlus HTML, WeCom/ServerChan Markdown)
    top_signals = "；".join(
        f"{s.get('sentiment', '')} {s.get('event_summary', '')}"
        for s in analysis.get("signals", [])[:2]
    )
    short_summary = f"{analysis.get('core_conclusion', '')[:160]}\n{top_signals}".strip()

    if skip_push or dry_run:
        logger.info("Dry-run / skip-push enabled. Personal WeChat preview:\n%s", md_msg)
    else:
        res = notify_personal_wechat(
            title,
            md_msg,
            html_content=oa_html,
            short_summary=short_summary,
            is_urgent=(mode == "intraday_alert"),
        )
        logger.info("Personal push results: %s", res)


def main() -> None:
    parser = argparse.ArgumentParser(description="Macro Stock Intelligence System")
    parser.add_argument(
        "--mode",
        choices=["morning_us", "afternoon_ashare", "premarket_us", "intraday_alert", "weekly_outlook"],
        required=True,
        help="Pipeline execution mode",
    )
    parser.add_argument("--dry-run", action="store_true", help="Run without calling Gemini API or sending pushes")
    parser.add_argument("--skip-push", action="store_true", help="Run Gemini & dashboard update, skip WeChat push")
    args = parser.parse_args()
    run_pipeline(mode=args.mode, dry_run=args.dry_run, skip_push=args.skip_push)


if __name__ == "__main__":
    main()
