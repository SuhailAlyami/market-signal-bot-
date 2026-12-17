"""Forward-shadow scoring for EXPVIX with observed SPXW bid/ask quotes.

This module deliberately contains no detector parameters and no broker access.
It only enforces the frozen protocol in protocol_expvix_real.json: first
signal per 30 minutes, at most three per session, fresh uncrossed quotes,
exit at bid after 30 minutes, and a mandatory extra 1-point cost stress.
"""
from __future__ import annotations

import math
import random
import statistics as st
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
MAX_QUOTE_AGE_SECONDS = 10
MAX_SPREAD_POINTS = 0.75
MAX_SPREAD_PCT = 0.10
COST_STRESS_POINTS = 1.0
PROMOTE_N = 150
PROMOTE_MIN_SESSIONS = 100


def _aware(value):
    parsed = datetime.fromisoformat(value) if isinstance(value, str) else value
    if not isinstance(parsed, datetime) or parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("timezone-aware timestamp required")
    return parsed


def select_signals(signals):
    """First signal per 30 minutes, maximum three per NY session."""
    ordered = sorted(signals, key=lambda item: _aware(item["detected_at"]))
    selected, last_by_day, count_by_day = [], {}, {}
    for signal in ordered:
        detected = _aware(signal["detected_at"])
        day = detected.astimezone(NY).date().isoformat()
        if count_by_day.get(day, 0) >= 3:
            continue
        last = last_by_day.get(day)
        if last is not None and detected - last < timedelta(minutes=30):
            continue
        selected.append(signal)
        last_by_day[day] = detected
        count_by_day[day] = count_by_day.get(day, 0) + 1
    return selected


def _quote_ok(quote, *, right, expiry, at):
    try:
        bid, ask = float(quote["bid"]), float(quote["ask"])
        strike = float(quote["strike"])
        quote_time = _aware(quote["quote_time"])
    except (KeyError, TypeError, ValueError):
        return False
    age = (at - quote_time).total_seconds()
    mid = (bid + ask) / 2
    return (
        quote.get("symbol") in ("SPX", "SPXW")
        and quote.get("expiry") == expiry
        and quote.get("right") == right
        and quote.get("live_verified") is True
        and isinstance(quote.get("contract_id"), int)
        and not isinstance(quote.get("contract_id"), bool)
        and quote["contract_id"] > 0
        and bool(str(quote.get("source", "")).strip())
        and (quote.get("market_data_type") == 1 or quote.get("feed_status") == "REALTIME")
        and quote.get("size_status") == "provided"
        and all(isinstance(quote.get(k), (int, float)) and not isinstance(quote.get(k), bool)
                and math.isfinite(float(quote[k])) and float(quote[k]) >= 0
                for k in ("bid_size", "ask_size"))
        and all(math.isfinite(x) for x in (bid, ask, strike))
        and strike > 0 and strike % 5 == 0
        and 0 < bid <= ask
        and ask - bid <= MAX_SPREAD_POINTS
        and mid > 0 and (ask - bid) / mid <= MAX_SPREAD_PCT
        and 0 <= age <= MAX_QUOTE_AGE_SECONDS
    )


def score_trade(signal, entry_quote, exit_quote, *, fees_points=0.0):
    """Score one selected signal; invalid quotes are censored, never modelled."""
    detected = _aware(signal["detected_at"])
    direction = signal.get("direction")
    if direction not in (1, -1):
        raise ValueError("direction must be 1 or -1")
    if not math.isfinite(fees_points) or fees_points < 0:
        raise ValueError("fees_points must be finite and non-negative")
    day = detected.astimezone(NY).date().isoformat()
    right = "C" if direction > 0 else "P"
    base = {"event_id": signal.get("event_id"), "day": day,
            "detected_at": detected.isoformat(), "direction": direction,
            "research_only": True, "execution_assumed": False}
    if not _quote_ok(entry_quote, right=right, expiry=day, at=detected):
        return {**base, "status": "censored", "reason": "invalid_or_stale_entry_quote"}
    exit_at = detected + timedelta(minutes=30)
    if not _quote_ok(exit_quote, right=right, expiry=day, at=exit_at):
        return {**base, "status": "censored", "reason": "invalid_or_stale_exit_quote"}
    if (float(entry_quote["strike"]) != float(exit_quote["strike"])
            or entry_quote.get("contract_id") != exit_quote.get("contract_id")
            or entry_quote.get("source") != exit_quote.get("source")):
        return {**base, "status": "censored", "reason": "contract_mismatch"}
    net = float(exit_quote["bid"]) - float(entry_quote["ask"]) - fees_points
    return {**base, "status": "scored", "strike": float(entry_quote["strike"]),
            "contract_id": entry_quote["contract_id"], "source": entry_quote["source"],
            "entry_quote_time": entry_quote["quote_time"], "exit_quote_time": exit_quote["quote_time"],
            "entry_bid_size": entry_quote["bid_size"], "entry_ask_size": entry_quote["ask_size"],
            "exit_bid_size": exit_quote["bid_size"], "exit_ask_size": exit_quote["ask_size"],
            "entry_ask": float(entry_quote["ask"]), "exit_bid": float(exit_quote["bid"]),
            "fees_points": fees_points, "net_points": net,
            "stressed_net_points": net - COST_STRESS_POINTS}


def event_metrics(signals, events, *, sessions_observed=None):
    """Greedy one-to-one matching; lead is onset minus actual receipt time."""
    ordered_signals = sorted(signals, key=lambda item: _aware(item["detected_at"]))
    ordered_events = sorted(events, key=lambda item: _aware(item["onset_at"]))
    used_events, leads = set(), []
    matched_signals = 0
    for signal in ordered_signals:
        detected = _aware(signal["detected_at"])
        for index, event in enumerate(ordered_events):
            if index in used_events or event.get("direction") != signal.get("direction"):
                continue
            onset = _aware(event["onset_at"])
            # A signal may confirm shortly after onset, but cannot claim an
            # event whose 30-minute outcome window has already passed.
            if detected - timedelta(minutes=30) <= onset <= detected + timedelta(minutes=30):
                used_events.add(index)
                matched_signals += 1
                leads.append((onset - detected).total_seconds() / 60)
                break
    false_alarms = len(ordered_signals) - matched_signals
    return {
        "signals": len(ordered_signals), "events": len(ordered_events),
        "matched_signals": matched_signals, "matched_events": len(used_events),
        "precision": matched_signals / len(ordered_signals) if ordered_signals else None,
        "recall": len(used_events) / len(ordered_events) if ordered_events else None,
        "false_alarms": false_alarms,
        "false_alarms_per_session": (
            false_alarms / sessions_observed if sessions_observed else None),
        "median_lead_minutes": st.median(leads) if leads else None,
        "early_match_rate": (
            sum(lead > 0 for lead in leads) / len(leads) if leads else None),
    }


def promotion_verdict(trades, *, baseline_precision=None, precision=None):
    scored = [t for t in trades if t.get("status") == "scored"
              and isinstance(t.get("stressed_net_points"), (int, float))]
    sessions = {t.get("day") for t in scored if t.get("day")}
    if len(scored) < PROMOTE_N or len(sessions) < PROMOTE_MIN_SESSIONS:
        return {"verdict": f"COLLECTING ({len(scored)}/{PROMOTE_N})",
                "n": len(scored), "sessions": len(sessions),
                "stressed_net_ci95": None}
    by_day = {}
    for trade in scored:
        by_day.setdefault(trade["day"], []).append(float(trade["stressed_net_points"]))
    days = sorted(by_day)
    rng = random.Random(20261218)
    means = []
    for _ in range(2000):
        picked = []
        for _day in days:
            picked.extend(by_day[rng.choice(days)])
        means.append(st.mean(picked))
    means.sort()
    ci = [means[int(0.025 * 1999)], means[int(0.975 * 1999)]]
    beats_baseline = (
        baseline_precision is not None and precision is not None
        and precision > baseline_precision)
    return {"verdict": "PROMOTE" if ci[0] > 0 and beats_baseline else "DROP",
            "n": len(scored), "sessions": len(sessions),
            "mean_stressed_net_points": st.mean(
                float(t["stressed_net_points"]) for t in scored),
            "stressed_net_ci95": ci,
            "precision": precision, "baseline_precision": baseline_precision}
