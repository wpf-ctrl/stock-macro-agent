"""Collect US equity, semiconductor, crypto, and macro liquidity snapshots via yfinance with Stooq fallback."""

from __future__ import annotations

import csv
import io
import logging
from typing import Any

import requests
import yfinance as yf

from src.config import US_MARKET_TICKERS

logger = logging.getLogger(__name__)

STOOQ_MAP: dict[str, str] = {
    "^IXIC": "^ndq",
    "^GSPC": "^spx",
    "^DJI": "^dji",
    "NVDA": "nvda.us",
    "MU": "mu.us",
    "TSM": "tsm.us",
    "AAPL": "aapl.us",
    "MSFT": "msft.us",
    "GC=F": "xauusd",
    "BTC-USD": "btcusd",
}


def _fetch_stooq_fallback() -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for symbol, stooq_sym in STOOQ_MAP.items():
        label = US_MARKET_TICKERS[symbol]
        try:
            url = f"https://stooq.com/q/d/l/?s={stooq_sym}&i=d"
            resp = requests.get(url, timeout=6)
            resp.raise_for_status()
            rows = list(csv.DictReader(io.StringIO(resp.text)))
            if len(rows) >= 2:
                prev = float(rows[-2]["Close"])
                latest = float(rows[-1]["Close"])
                pct = ((latest - prev) / prev) * 100.0 if prev else 0.0
                results.append(
                    {
                        "symbol": symbol,
                        "name": label,
                        "price": round(latest, 2),
                        "change_pct": round(pct, 2),
                    }
                )
        except Exception as exc:
            logger.debug("Stooq fallback failed for %s: %s", symbol, exc)
    return results


def fetch_us_market_snapshot() -> list[dict[str, Any]]:
    """Fetch latest close and daily percentage change for key US/macro tickers."""
    results: list[dict[str, Any]] = []
    symbols = list(US_MARKET_TICKERS.keys())

    try:
        data = yf.download(
            tickers=symbols,
            period="5d",
            interval="1d",
            group_by="ticker",
            progress=False,
            threads=True,
        )
    except Exception as exc:
        logger.warning("yfinance batch download failed: %s", exc)
        data = None

    if data is not None and not data.empty:
        for symbol, label in US_MARKET_TICKERS.items():
            try:
                series = None
                if len(symbols) == 1:
                    series = data["Close"].dropna()
                elif symbol in data.columns.get_level_values(0):
                    series = data[symbol]["Close"].dropna()

                if series is not None and len(series) >= 2:
                    latest = float(series.iloc[-1])
                    prev = float(series.iloc[-2])
                    pct = ((latest - prev) / prev) * 100.0 if prev else 0.0
                    results.append(
                        {
                            "symbol": symbol,
                            "name": label,
                            "price": round(latest, 2),
                            "change_pct": round(pct, 2),
                        }
                    )
            except Exception as exc:
                logger.warning("Failed to parse %s (%s): %s", symbol, label, exc)

    if not results:
        logger.info("Using Stooq fallback for US market snapshot.")
        results = _fetch_stooq_fallback()

    return results
