"""Update static JSON data files for the GitHub Pages / Vercel interactive dashboard."""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any

import pytz

from src.config import DATA_DIR

logger = logging.getLogger(__name__)
BJT = pytz.timezone("Asia/Shanghai")


def update_dashboard_data(
    mode: str,
    analysis: dict[str, Any],
    us_market: list[dict[str, Any]],
    ashare_market: dict[str, Any],
    news_count: int,
) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    now_bjt = datetime.now(BJT)

    record = {
        "id": now_bjt.strftime("%Y%m%d_%H%M%S"),
        "mode": mode,
        "generated_at": now_bjt.strftime("%Y-%m-%d %H:%M:%S BJT"),
        "news_count": news_count,
        "analysis": analysis,
        "us_market": us_market,
        "ashare_market": ashare_market,
    }

    latest_path = DATA_DIR / "latest.json"
    latest_path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")

    history_path = DATA_DIR / "history.json"
    history: list[dict[str, Any]] = []
    if history_path.exists():
        try:
            history = json.loads(history_path.read_text(encoding="utf-8"))
        except Exception:
            history = []

    history.insert(0, record)
    history = history[:30]
    history_path.write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.info("Updated dashboard JSON at %s (history size=%d)", latest_path, len(history))
