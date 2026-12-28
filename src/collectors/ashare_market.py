"""Collect A-share index performance and sector fund flows via akshare with Sina fallback."""

from __future__ import annotations

import logging
from typing import Any

import requests

logger = logging.getLogger(__name__)

TARGET_INDICES = {
    "000001": "上证指数",
    "399001": "深证成指",
    "399006": "创业板指",
    "000688": "科创50",
    "000300": "沪深300",
}

SINA_INDEX_MAP = {
    "sh000001": ("000001", "上证指数"),
    "sz399001": ("399001", "深证成指"),
    "sz399006": ("399006", "创业板指"),
    "sh000688": ("000688", "科创50"),
    "sh000300": ("000300", "沪深300"),
}


def _fetch_sina_indices() -> list[dict[str, Any]]:
    indices: list[dict[str, Any]] = []
    try:
        codes = ",".join(SINA_INDEX_MAP.keys())
        resp = requests.get(
            f"https://hq.sinajs.cn/list={codes}",
            headers={"Referer": "https://finance.sina.com.cn"},
            timeout=6,
        )
        resp.raise_for_status()
        for line in resp.text.splitlines():
            if '="' not in line:
                continue
            key = line.split('="')[0].split("_")[-1]
            vals = line.split('="')[1].rstrip('";').split(",")
            if len(vals) > 3 and key in SINA_INDEX_MAP:
                code, name = SINA_INDEX_MAP[key]
                prev_close = float(vals[2])
                latest = float(vals[3])
                pct = ((latest - prev_close) / prev_close) * 100.0 if prev_close else 0.0
                indices.append(
                    {
                        "code": code,
                        "name": name,
                        "price": round(latest, 2),
                        "change_pct": round(pct, 2),
                        "amount_yi": round(float(vals[9]) / 1e8, 1) if len(vals) > 9 else 0.0,
                    }
                )
    except Exception as exc:
        logger.warning("Sina A-share index fallback failed: %s", exc)
    return indices


def fetch_ashare_snapshot() -> dict[str, Any]:
    """Fetch A-share major indices and top/bottom industry sectors."""
    snapshot: dict[str, Any] = {
        "indices": [],
        "top_sectors": [],
        "bottom_sectors": [],
    }

    try:
        import akshare as ak
    except ImportError:
        logger.warning("akshare not installed; using Sina fallback for A-share indices.")
        snapshot["indices"] = _fetch_sina_indices()
        return snapshot

    # 1. Major indices (prefer Sina first for stability on cloud IPs, fallback to akshare)
    snapshot["indices"] = _fetch_sina_indices()
    if not snapshot["indices"]:
        try:
            idx_fn = getattr(ak, "index_zh_spot_em", None) or getattr(ak, "stock_zh_index_spot_em", None)
            df_idx = idx_fn() if idx_fn else None
            if df_idx is not None and not df_idx.empty:
                filtered = df_idx[df_idx["代码"].isin(TARGET_INDICES.keys())]
                for _, row in filtered.iterrows():
                    code = str(row["代码"])
                    snapshot["indices"].append(
                        {
                            "code": code,
                            "name": TARGET_INDICES.get(code, str(row["名称"])),
                            "price": round(float(row["最新价"]), 2),
                            "change_pct": round(float(row["涨跌幅"]), 2),
                            "amount_yi": round(float(row.get("成交额", 0)) / 1e8, 1),
                        }
                    )
        except Exception as exc:
            logger.warning("Failed to fetch A-share indices via akshare: %s", exc)

    # 2. Industry sector performance
    try:
        df_board = ak.stock_board_industry_name_em()
        if df_board is not None and not df_board.empty:
            df_sorted = df_board.sort_values(by="涨跌幅", ascending=False)
            for _, row in df_sorted.head(8).iterrows():
                snapshot["top_sectors"].append(
                    {
                        "name": str(row["板块名称"]),
                        "change_pct": round(float(row["涨跌幅"]), 2),
                        "leader": str(row.get("领涨股票", "")),
                    }
                )
            for _, row in df_sorted.tail(5).iterrows():
                snapshot["bottom_sectors"].append(
                    {
                        "name": str(row["板块名称"]),
                        "change_pct": round(float(row["涨跌幅"]), 2),
                        "leader": str(row.get("领涨股票", "")),
                    }
                )
    except Exception as exc:
        logger.warning("Failed to fetch A-share industry boards: %s", exc)

    return snapshot
