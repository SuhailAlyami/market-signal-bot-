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
import math
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

URL = "https://query1.finance.yahoo.com/v8/finance/chart/%5EGSPC?interval=1m&range=1d"
SOURCE = "Yahoo ^GSPC 1m spot (unverified)"
MAX_AGE_SECONDS = 120
MAX_FUTURE_SECONDS = 5


def parse_spot(payload, received_at):
    """Return a freshness-labelled spot dict; usable only when fresh."""
    base = {"source": SOURCE, "live_verified": False,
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


def fetch_spot(*, timeout=10, opener=urlopen, now_fn=time.time):
    """One request only. HTTP 429 is reported, never retried here."""
    request = Request(URL, headers={"User-Agent": "SuhailHunter-Research/1.0",
                                    "Accept": "application/json"})
    try:
        with opener(request, timeout=timeout) as response:
            payload = json.load(response)
    except HTTPError as exc:
        return {"source": SOURCE, "status": "PROVIDER_ERROR",
                "http_status": exc.code, "live_verified": False,
                "suitable_for_order": False, "usable": False}
    except (URLError, OSError, ValueError, TimeoutError) as exc:
        return {"source": SOURCE, "status": "PROVIDER_ERROR",
                "reason": type(exc).__name__, "live_verified": False,
                "suitable_for_order": False, "usable": False}
    return parse_spot(payload, now_fn())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=float, default=10)
    args = parser.parse_args()
    print(json.dumps(fetch_spot(timeout=args.timeout), ensure_ascii=False))
