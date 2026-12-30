"""Collect US equity, semiconductor, crypto, and macro liquidity snapshots via yfinance with per-ticker retry & Stooq fallback."""

from __future__ import annotations

import csv
import io
import logging
import time
from typing import Any

import requests
import yfinance as yf

from src.config import US_MARKET_TICKERS

logger = logging.getLogger(__name__)

MAX_TICKER_RETRIES = 2
RETRY_DELAY_SECONDS = 1.5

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


def _build_record(symbol: str, label: str, prev: float, latest: float) -> dict[str, Any]:
    pct = ((latest - prev) / prev) * 100.0 if prev else 0.0
    return {
        "symbol": symbol,
        "name": label,
        "price": round(latest, 2),
        "change_pct": round(pct, 2),
    }


def _fetch_single_yfinance(symbol: str, label: str, max_retries: int = MAX_TICKER_RETRIES) -> dict[str, Any] | None:
    """Retry a single missing ticker via yfinance up to max_retries times."""
    for attempt in range(1, max_retries + 1):
        try:
            hist = yf.Ticker(symbol).history(period="5d")
            series = hist["Close"].dropna()
            if len(series) >= 2:
                return _build_record(symbol, label, float(series.iloc[-2]), float(series.iloc[-1]))
        except Exception as exc:
            err_msg = str(exc)
            logger.debug("yfinance single retry %d/%d failed for %s: %s", attempt, max_retries, symbol, err_msg)
            if "Too Many Requests" in err_msg or "Rate limited" in err_msg:
                break
        if attempt < max_retries:
            time.sleep(RETRY_DELAY_SECONDS)
    return None


def _fetch_single_stooq(symbol: str, label: str, max_retries: int = MAX_TICKER_RETRIES) -> dict[str, Any] | None:
    """Fallback to Stooq CSV for a single missing ticker up to max_retries times."""
    stooq_sym = STOOQ_MAP.get(symbol)
    if not stooq_sym:
        return None
    url = f"https://stooq.com/q/d/l/?s={stooq_sym}&i=d"
    for attempt in range(1, max_retries + 1):
        try:
            resp = requests.get(url, timeout=6)
            resp.raise_for_status()
            rows = list(csv.DictReader(io.StringIO(resp.text)))
            if len(rows) >= 2:
                return _build_record(symbol, label, float(rows[-2]["Close"]), float(rows[-1]["Close"]))
        except Exception as exc:
            logger.debug("Stooq retry %d/%d failed for %s: %s", attempt, max_retries, symbol, exc)
        if attempt < max_retries:
            time.sleep(RETRY_DELAY_SECONDS)
    return None


def fetch_us_market_snapshot() -> list[dict[str, Any]]:
    """Fetch latest close and daily percentage change for key US/macro tickers."""
    fetched: dict[str, dict[str, Any]] = {}
    symbols = list(US_MARKET_TICKERS.keys())
    rate_limited = False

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
        if "Too Many Requests" in str(exc) or "Rate limited" in str(exc):
            rate_limited = True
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
                    fetched[symbol] = _build_record(symbol, label, float(series.iloc[-2]), float(series.iloc[-1]))
            except Exception as exc:
                logger.warning("Failed to parse %s (%s): %s", symbol, label, exc)

    # Per-ticker bounded retry + Stooq fallback for any missing tickers (e.g. GC=F, BTC-USD)
    missing = [s for s in symbols if s not in fetched]
    if missing:
        logger.info("Missing %d ticker(s) from batch download (%s); running bounded per-ticker fallback.", len(missing), ", ".join(missing))
        for symbol in missing:
            label = US_MARKET_TICKERS[symbol]
            rec = None
            if not rate_limited:
                rec = _fetch_single_yfinance(symbol, label)
            if rec is None:
                rec = _fetch_single_stooq(symbol, label)
            if rec is not None:
                fetched[symbol] = rec
                logger.info("Recovered missing ticker %s (%s) via fallback.", symbol, label)
            else:
                logger.warning("Ticker %s (%s) unavailable after %d retries + Stooq fallback.", symbol, label, MAX_TICKER_RETRIES)

    # Preserve canonical display order
    return [fetched[s] for s in symbols if s in fetched]
