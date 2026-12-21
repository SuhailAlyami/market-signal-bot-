"""Forward arrival logging for Yahoo ^GSPC spot (MIUS Suhail Hunter step 2).

Research only: no orders, no alerts, no production alert behavior change.
Each run makes at most one request (via spx_spot.fetch_spot, which caches
per symbol for 20 s in-process and never retries), records event time,
receipt time, measured age and quality per docs/DATA_CONTRACT.md, and
fails closed: stale/future/malformed/provider-error readings (including
HTTP 429) are logged as INVALID and are never usable. A fresh reading is
RESEARCH_ONLY, never LIVE_VERIFIED: Yahoo publishes no SLA for this
endpoint, so arrival logging over forward sessions is exactly the
evidence still missing.

Outside the regular New York session no request is made at all (there is
no cash print to log), unless --force is given for a manual probe.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import time
from datetime import datetime, time as dtime, timezone
from zoneinfo import ZoneInfo

from spx_spot import fetch_spot

SOURCE = "yahoo_gspc_chart_1m"
INSTRUMENT = "SPX_CASH"
NY = ZoneInfo("America/New_York")


def session_of(epoch_seconds):
    """Coarse NY session label. Holidays/early closes are not modelled;
    a holiday print would arrive stale and be rejected by the age gate."""
    local = datetime.fromtimestamp(epoch_seconds, tz=NY)
    if local.weekday() >= 5:
        return "closed"
    t = local.time()
    if dtime(4, 0) <= t < dtime(9, 30):
        return "premarket"
    if dtime(9, 30) <= t < dtime(16, 0):
        return "regular"
    if dtime(16, 0) <= t < dtime(20, 0):
        return "afterhours"
    return "closed"


def _iso(epoch_seconds):
    if epoch_seconds is None:
        return None
    return datetime.fromtimestamp(epoch_seconds, tz=timezone.utc).isoformat()


def build_record(spot, receipt_epoch=None):
    """Map one spx_spot result to a DATA_CONTRACT record. Pure function."""
    receipt = receipt_epoch
    if receipt is None:
        receipt = spot.get("received_at") if spot else None
    if receipt is None:
        receipt = time.time()
    status = (spot or {}).get("status", "NO_RESULT")
    usable = bool(spot and spot.get("usable"))
    quality = "RESEARCH_ONLY" if usable else "INVALID"
    event_epoch = spot.get("market_time") if spot else None
    age_ms = None
    if event_epoch is not None:
        age_ms = round((receipt - float(event_epoch)) * 1000)
    record = {
        "source": SOURCE,
        "instrument": INSTRUMENT,
        "price": spot.get("price") if spot else None,
        "event_timestamp": _iso(event_epoch),
        "receipt_timestamp": _iso(receipt),
        "age_ms": age_ms,
        "session": session_of(receipt),
        "quality_status": quality,
        "spot_status": status,
        "usable": usable,
        "live_verified": False,
        "suitable_for_order": False,
    }
    if spot and spot.get("http_status") is not None:
        record["http_status"] = spot["http_status"]
    if spot and spot.get("reason"):
        record["reason"] = spot["reason"]
    return record


def append_record(path, record):
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    return record


def summarize(records):
    """Age/quality/gap summary over logged records. Pure function."""
    ages = sorted(r["age_ms"] for r in records
                  if r.get("age_ms") is not None and r.get("usable"))
    receipts = sorted(
        datetime.fromisoformat(r["receipt_timestamp"]).timestamp()
        for r in records if r.get("receipt_timestamp"))
    gaps = [b - a for a, b in zip(receipts, receipts[1:])]
    quality = {}
    for r in records:
        quality[r.get("quality_status", "INVALID")] = \
            quality.get(r.get("quality_status", "INVALID"), 0) + 1
    sessions = sorted({
        datetime.fromisoformat(r["receipt_timestamp"]).astimezone(NY).date().isoformat()
        for r in records
        if r.get("receipt_timestamp") and r.get("session") == "regular"})

    def pct(p):
        if not ages:
            return None
        idx = min(len(ages) - 1, max(0, int(round(p / 100 * (len(ages) - 1)))))
        return ages[idx]

    return {
        "records": len(records),
        "usable": sum(1 for r in records if r.get("usable")),
        "quality_counts": quality,
        "http_429": sum(1 for r in records if r.get("http_status") == 429),
        "age_ms_median": statistics.median(ages) if ages else None,
        "age_ms_p95": pct(95),
        "age_ms_max": ages[-1] if ages else None,
        "max_receipt_gap_seconds": round(max(gaps), 1) if gaps else None,
        "regular_sessions": sessions,
        "regular_session_count": len(sessions),
    }


def collect_once(out_path, *, force=False, fetch_fn=fetch_spot, now_fn=time.time):
    """One gated collection. Returns (record_or_skip, fetched_bool)."""
    now = now_fn()
    if not force and session_of(now) != "regular":
        return {"skipped": True, "session": session_of(now),
                "receipt_timestamp": _iso(now)}, False
    spot = fetch_fn()  # exactly one request; 429 is reported, never retried
    record = build_record(spot, receipt_epoch=spot.get("received_at", now_fn()))
    append_record(out_path, record)
    return record, True


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="mius_arrival_log.jsonl")
    parser.add_argument("--force", action="store_true",
                        help="fetch even outside the regular session (manual probe)")
    parser.add_argument("--summarize", metavar="PATH",
                        help="summarize an existing JSONL log and exit")
    args = parser.parse_args(argv)
    if args.summarize:
        with open(args.summarize, encoding="utf-8") as fh:
            records = [json.loads(line) for line in fh if line.strip()]
        print(json.dumps(summarize(records), ensure_ascii=False, indent=2))
        return 0
    record, fetched = collect_once(args.out, force=args.force)
    print(json.dumps(record, ensure_ascii=False, sort_keys=True))
    # Logging an INVALID record is a successful observation, not a usable
    # signal; exit 0 so schedulers keep the evidence. Nothing here alerts.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
