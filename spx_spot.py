"""Fast SPX cash spot check from Yahoo ^GSPC, freshness-labelled, fail-closed.

Measured 2026-12-21 19:30 UTC during the regular session: one chart request
returned regularMarketTime 1 second old, while Yahoo ES=F (CME) is documented
10 minutes delayed. That single measurement does not make this a verified
live feed: Yahoo publishes no SLA for this endpoint, automated collection is
restricted by Yahoo's terms, and rate limits (HTTP 429) occur. So every
reading carries its measured age, readings older than MAX_AGE_SECONDS are
rejected, `live_verified` is always False, and nothing here may unlock
executable alerts or orders. Pre-market there is no cash print, so the
pre-open message keeps using ES=F futures with its delay labelled.

One request per invocation, no retries: on HTTP 429 the caller must stop
asking Yahoo, not hammer it.
"""
from __future__ import annotations

import argparse
import json
import urllib.parse
import math
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

URL = "https://query1.finance.yahoo.com/v8/finance/chart/%5EGSPC?interval=1m&range=1d"
SOURCE = "Yahoo ^GSPC 1m spot (unverified)"
MAX_AGE_SECONDS = 120
MAX_FUTURE_SECONDS = 5


def parse_spot(payload, received_at, source=SOURCE):
    """Return a freshness-labelled spot dict; usable only when fresh."""
    base = {"source": source, "live_verified": False,
            "suitable_for_order": False, "usable": False}
    try:
        meta = payload["chart"]["result"][0]["meta"]
        price = float(meta["regularMarketPrice"])
        market_time = float(meta["regularMarketTime"])
    except (KeyError, IndexError, TypeError, ValueError):
        return {**base, "status": "UNEXPECTED_SCHEMA"}
    if not math.isfinite(price) or price <= 0:
        return {**base, "status": "INVALID_PRICE"}
    age = received_at - market_time
    result = {**base, "price": price, "market_time": market_time,
              "received_at": received_at, "age_seconds": round(age, 1)}
    if age < -MAX_FUTURE_SECONDS:
        return {**result, "status": "FUTURE_REJECTED"}
    if age > MAX_AGE_SECONDS:
        return {**result, "status": "STALE_REJECTED"}
    return {**result, "status": "FRESH_UNVERIFIED", "usable": True}


_CACHE = {}
CACHE_TTL_SECONDS = 20  # in-process rate limit: at most one request per symbol per TTL


def fetch_quote(symbol, *, timeout=10, opener=None, now_fn=time.time):
    """One request only, cached per symbol for CACHE_TTL_SECONDS so alert
    paths cannot hammer Yahoo. HTTP 429 is reported, never retried here.
    Measured 2026-12-21 19:42 UTC in-session ages: SPY 0.7s, ^GSPC ~1s,
    ES=F 601s, ^VIX/^VIX1D ~912s -- only cash equity/index quotes are fast;
    futures and vol indexes stay delayed and fail the 120s freshness gate."""
    source = SOURCE if symbol == "^GSPC" else f"Yahoo {symbol} 1m spot (unverified)"
    now = now_fn()
    if opener is None:
        cached = _CACHE.get(symbol)
        if cached and now - cached[0] < CACHE_TTL_SECONDS:
            return cached[1]
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/"
           f"{urllib.parse.quote(symbol, safe='')}?interval=1m&range=1d")
    request = Request(url, headers={"User-Agent": "SuhailHunter-Research/1.0",
                                    "Accept": "application/json"})
    try:
        with (opener or urlopen)(request, timeout=timeout) as response:
            payload = json.load(response)
    except HTTPError as exc:
        result = {"source": source, "status": "PROVIDER_ERROR",
                  "http_status": exc.code, "live_verified": False,
                  "suitable_for_order": False, "usable": False}
    except (URLError, OSError, ValueError, TimeoutError) as exc:
        result = {"source": source, "status": "PROVIDER_ERROR",
                  "reason": type(exc).__name__, "live_verified": False,
                  "suitable_for_order": False, "usable": False}
    else:
        result = parse_spot(payload, now_fn(), source=source)
    if opener is None:
        _CACHE[symbol] = (now, result)
    return result


def fetch_spot(**kwargs):
    """SPX cash spot (^GSPC). See fetch_quote for rate-limit behaviour."""
    return fetch_quote("^GSPC", **kwargs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=float, default=10)
    args = parser.parse_args()
    print(json.dumps(fetch_spot(timeout=args.timeout), ensure_ascii=False))


def spot_line(spot):
    """Arabic context line for alert messages, or None when the reading is
    not usable (stale, rate-limited, malformed): fail closed, never show a
    stale price as current. Context only; never an order price."""
    if not spot or not spot.get("usable"):
        return None
    try:
        price = float(spot["price"])
        age = float(spot["age_seconds"])
    except (KeyError, TypeError, ValueError):
        return None
    return (f"SPX الآن {price:,.2f} | المصدر: {SOURCE} | عمر القراءة {age:.0f} ثانية"
            f" — تحقق من سعر الوسيط قبل أي قرار.")
