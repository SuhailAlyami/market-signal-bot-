"""Render wrapper for the single 1m Hunter shadow runtime; experimental alerts OFF."""
from __future__ import annotations

import json
import logging
import os
import urllib.parse
import urllib.request
import threading
from datetime import datetime, timezone
from pathlib import Path

from hunter_runtime import HunterRuntime, SOURCE, format_research_event
from operational_gate import DailyNotificationGate, ScenarioDeliveryLedger, load_readiness_evidence
from poll_schedule import aligned_poll_delay, parse_poll_seconds

LOG = logging.getLogger("suhail.globex")
_STATUS = {"status": "not_started", "alerts_enabled": False, "readiness": "NOT_READY",
           "mode": "SHADOW", "orders_enabled": False, "symbols": {}}
_THREAD = None


def get_status(now=None):
    """JSON-safe snapshot for /health, including unavailable/stale market data."""
    snapshot = json.loads(json.dumps(_STATUS))
    if "readiness_gate" not in snapshot:
        snapshot["readiness_gate"] = load_readiness_evidence(now=now)
        snapshot["readiness"] = snapshot["readiness_gate"]["readiness"]
        snapshot["mode"] = snapshot["readiness_gate"]["mode"]
    if snapshot.get("timestamp"):
        now = now or datetime.now(timezone.utc)
        age = max(0., (now - datetime.fromisoformat(snapshot["timestamp"])).total_seconds())
        snapshot["heartbeat_age_seconds"] = age
        interval = parse_poll_seconds("HUNTER_CHECK_SECONDS", default=60, minimum=60)
        if age > max(180, interval * 3):
            snapshot["last_status"] = snapshot["status"]
            snapshot["status"] = "worker_stalled"
    return snapshot


def ibkr_bars(symbol):
    from ibkr_market_data import fetch_bars
    return fetch_bars(symbol)


def create_runtime(state_dir=None):
    directory = Path(state_dir or os.getenv("HUNTER_STATE_DIR", ".hunter-state"))
    return HunterRuntime(directory / "state-ibkr.json", directory / "shadow-ibkr.jsonl")


def run_once(runtime=None, now=None, fetcher=None):
    global _STATUS
    runtime = runtime or create_runtime()
    live_clock = (lambda: datetime.now(timezone.utc)) if now is None else None
    result = runtime.poll(now or datetime.now(timezone.utc), fetcher or ibkr_bars, clock=live_clock)
    _STATUS = result["heartbeat"]
    LOG.info("Hunter heartbeat %s", json.dumps(_STATUS, ensure_ascii=False))
    return result



def send_shadow_telegram(events, heartbeat, token=None, chat_id=None, gate=None, ledger=None, now=None):
    """Send labelled research observations through the shared daily gate.

    Canonical events are notify-ineligible by default, so this remains a
    no-op in shadow mode.  If a reviewed research event is ever made
    eligible, EXIT/INVALIDATION is sent only for a scenario whose TRIGGER
    reached Telegram, and it bypasses the entry cap.
    """
    token = token or os.getenv("TELEGRAM_BOT_TOKEN", "")
    chat_id = chat_id or os.getenv("TELEGRAM_CHAT_ID", "")
    if not token or not chat_id:
        return 0
    now = now or datetime.now(timezone.utc)
    state_dir = Path(os.getenv("HUNTER_STATE_DIR", ".hunter-state"))
    gate = gate or DailyNotificationGate.from_env(state_dir)
    ledger = ledger or ScenarioDeliveryLedger.from_directory(state_dir)
    delivered = 0
    for event in events:
        is_exit = event.get("state") in ("EXIT", "INVALIDATION")
        if is_exit:
            if not ledger.has(event.get("scenario_id"), channel="telegram"):
                continue
        else:
            if heartbeat.get("status") != "ok":
                continue
            if not event.get("notify_eligible", False):
                continue
            if event.get("state") not in ("SETUP", "TRIGGER"):
                continue
            if event.get("source") != SOURCE:
                continue
            delay = event.get("detection_delay_seconds")
            if delay is None or not (0 <= delay <= 90):
                continue
        allowed, _reason = gate.reserve_event(event, channel="telegram", now=now)
        if not allowed:
            continue
        message = format_research_event(event)
        payload = urllib.parse.urlencode({"chat_id": chat_id, "text": message}).encode()
        try:
            with urllib.request.urlopen(
                urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", data=payload),
                timeout=8,
            ) as response:
                if response.status == 200:
                    delivered += 1
                    if event.get("state") == "TRIGGER":
                        ledger.mark(event.get("scenario_id"), channel="telegram")
                    elif is_exit:
                        ledger.mark(event.get("scenario_id"), channel="telegram", kind=event["state"])
        except Exception as exc:
            LOG.warning("Hunter Telegram delivery failed: %s", type(exc).__name__)
    return delivered

def start_worker(token=None, chat_id=None):
    """Keep bootstrap compatibility; Telegram credentials never gate detection."""
    global _THREAD
    if _THREAD and _THREAD.is_alive():
        return _THREAD
    # MCP collection is call-amplified (contract/snapshot/history per symbol),
    # so the safe default/minimum remains 60s. Boundary alignment removes
    # arbitrary phase delay without increasing request rate.
    interval = parse_poll_seconds("HUNTER_CHECK_SECONDS", default=60, minimum=60)
    runtime = create_runtime()
    stop = threading.Event()
    LOG.warning("Hunter NOT READY: Telegram research observations gated by freshness; no SPX option recommendations")

    def loop():
        global _STATUS
        while not stop.is_set():
            started = datetime.now(timezone.utc)
            try:
                result = run_once(runtime)
                send_shadow_telegram(result['events'], result['heartbeat'], token, chat_id)
            except Exception as exc:
                _STATUS = {"status": "worker_error", "error_type": type(exc).__name__,
                           "timestamp": datetime.now(timezone.utc).isoformat(),
                           "alerts_enabled": False, "readiness": "NOT_READY"}
                LOG.warning("Hunter worker error: %s", type(exc).__name__)
            elapsed = (datetime.now(timezone.utc) - started).total_seconds()
            stop.wait(aligned_poll_delay(datetime.now(timezone.utc), interval, elapsed))

    _THREAD = threading.Thread(target=loop, daemon=True, name="hunter-shadow")
    _THREAD.start()
    return _THREAD


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Single underlying shadow observation, no notifications")
    parser.add_argument("--once", action="store_true", help="run a single observation (default)")
    parser.add_argument("--state-dir", default=None)
    args = parser.parse_args()
    result = run_once(create_runtime(args.state_dir))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["heartbeat"]["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())

