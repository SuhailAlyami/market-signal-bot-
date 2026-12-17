"""Summarize Hunter shadow journals without retuning the detector.

False-trigger rates are operational proxies over the recorded five-minute
underlying outcome.  Net figures subtract a fixed underlying-point cost;
they are not option P&L, fills, or lead time versus movement onset.
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")


def _median(values):
    return statistics.median(values) if values else None


def _mean(values):
    return statistics.fmean(values) if values else None


def _wilson(successes, total, z=1.959963984540054):
    if not total:
        return None
    p = successes / total
    denom = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denom
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denom
    return [max(0.0, centre - half), min(1.0, centre + half)]


def _session_date(record):
    for key in ("bar_end", "detected_at", "timestamp", "observed_at"):
        value = record.get(key)
        if not isinstance(value, str):
            continue
        try:
            parsed = datetime.fromisoformat(value)
        except ValueError:
            continue
        if parsed.tzinfo is not None:
            return parsed.astimezone(NY).date().isoformat()
    return None


def _points(outcome, event):
    value = outcome.get("underlying_points")
    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
        return float(value)
    # Older journals only stored bps plus the diagnostic entry reference.
    bps = outcome.get("underlying_return_bps")
    entry = outcome.get("entry_reference_price") or event.get("price")
    if (isinstance(bps, (int, float)) and not isinstance(bps, bool)
            and isinstance(entry, (int, float)) and not isinstance(entry, bool)
            and math.isfinite(bps) and math.isfinite(entry) and entry > 0):
        return float(entry) * float(bps) / 10000.0
    return None


def summarize(records, *, cost_points=1.0):
    if not math.isfinite(cost_points) or cost_points < 0:
        raise ValueError("cost_points must be finite and non-negative")
    def dedupe(items):
        seen, kept = set(), []
        for item in items:
            key = item.get("event_id")
            if key is not None and key in seen:
                continue
            if key is not None:
                seen.add(key)
            kept.append(item)
        return kept
    events = dedupe([r for r in records if r.get("record_type") == "event"])
    outcomes = dedupe([r for r in records if r.get("record_type") == "outcome"])
    states = Counter(r.get("state") for r in events)
    event_by_id = {r.get("event_id"): r for r in events}
    observed = [r for r in outcomes if r.get("status") == "observed"]
    censored = [r for r in outcomes if r.get("status") != "observed"]
    trigger_outcomes = [r for r in observed
                        if event_by_id.get(r.get("event_id"), {}).get("state") == "TRIGGER"]
    scored = []
    for outcome in trigger_outcomes:
        event = event_by_id.get(outcome.get("event_id"), {})
        points = _points(outcome, event)
        if points is not None:
            scored.append((outcome, event, points))
    gross = [points for _, _, points in scored]
    net = [points - cost_points for points in gross]
    net2 = [points - 2.0 for points in gross]
    false_triggers = [item for item in scored if item[2] <= 0]
    net_wins = [value for value in net if value > 0]
    def finite_values(items, key, *, nonnegative=False):
        values = []
        for item in items:
            value = item.get(key)
            if (isinstance(value, (int, float)) and not isinstance(value, bool)
                    and math.isfinite(value) and (not nonnegative or value >= 0)):
                values.append(float(value))
        return values
    delays = finite_values(events, "detection_delay_seconds", nonnegative=True)
    returns = finite_values(trigger_outcomes, "underlying_return_bps")
    favorable = finite_values(trigger_outcomes, "favorable_excursion_bps")
    adverse = finite_values(trigger_outcomes, "adverse_excursion_bps")
    heartbeat_sessions = {_session_date(r) for r in records
                          if r.get("record_type") == "heartbeat"}
    heartbeat_sessions.discard(None)
    event_sessions = {_session_date(r) for r in events}
    event_sessions.discard(None)
    sessions_observed = len(heartbeat_sessions) or None
    setups = states.get("SETUP", 0)
    triggers = states.get("TRIGGER", 0)
    return {
        "events": len(events),
        "states": dict(states),
        # Events carry no scenario linkage; a rate above 1 means the journal
        # began mid-lifecycle or states are unlinked, so do not publish it.
        "setup_to_trigger_rate": (triggers / setups) if setups and triggers <= setups else None,
        "setup_to_trigger_note": "unlinked state counts; null when triggers exceed setups",
        "trigger_outcome_coverage": (len(scored) / triggers) if triggers else None,
        "plan_rejections": sum(1 for r in records if r.get("record_type") == "plan_rejection"),
        "observed_outcomes": len(observed),
        "censored_outcomes": len(censored),
        "trigger_outcomes": len(trigger_outcomes),
        "scored_trigger_outcomes": len(scored),
        "false_trigger_proxy_rate": (len(false_triggers) / len(scored)) if scored else None,
        "false_trigger_proxy_wilson95": _wilson(len(false_triggers), len(scored)),
        "net_win_rate_after_cost": (len(net_wins) / len(net)) if net else None,
        "net_win_rate_after_cost_wilson95": _wilson(len(net_wins), len(net)),
        "cost_points_assumed": cost_points,
        "mean_trigger_points_5m_gross": _mean(gross),
        "median_trigger_points_5m_gross": _median(gross),
        "mean_trigger_points_5m_net_cost_1": _mean([p - 1.0 for p in gross]),
        "median_trigger_points_5m_net_cost_1": _median([p - 1.0 for p in gross]),
        "mean_trigger_points_5m_net_cost_2": _mean(net2),
        "total_trigger_points_5m_net_cost_1": sum(p - 1.0 for p in gross) if gross else None,
        "sessions_observed_from_heartbeats": sessions_observed,
        "event_sessions": len(event_sessions),
        "false_triggers_per_observed_session": (
            len(false_triggers) / sessions_observed if sessions_observed else None),
        "triggers_per_observed_session": (
            triggers / sessions_observed if sessions_observed else None),
        "median_detection_delay_seconds": _median(delays),
        "median_trigger_return_bps_5m": _median(returns),
        "median_favorable_excursion_bps_5m": _median(favorable),
        "median_adverse_excursion_bps_5m": _median(adverse),
        "precision_recall_vs_movement_events": None,
        "precision_recall_note": "requires independent movement-event labels on unconsumed sessions",
        "lead_time_vs_movement_onset": None,
        "lead_time_note": "not observable from journal; requires movement-onset labels on unconsumed sessions",
        "option_pnl": None,
    }


def load_jsonl(path):
    records = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            records.append(json.loads(line))
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("journal")
    parser.add_argument("--cost-points", type=float, default=1.0)
    args = parser.parse_args()
    print(json.dumps(summarize(load_jsonl(args.journal), cost_points=args.cost_points),
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
