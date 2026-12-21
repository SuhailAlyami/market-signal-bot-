"""Frozen, interpretable direction baselines (MIUS Suhail Hunter step 2).

Protocol: docs/DIRECTION_BASELINE_PROTOCOL.md, frozen 2026-12-22 before
any scoring on forward sessions. Research only: these baselines exist so
a future detector must beat them on identical scope, out of sample.
No orders, no alerts, no production behavior.
"""
from __future__ import annotations

FROZEN_ON = "2026-12-22"
HORIZONS_MINUTES = (5, 15, 30)
# Direction label band per horizon, in SPX points: |move| <= band is
# SIDEWAYS. Frozen; changing a band restarts the forward count.
SIDEWAYS_BAND_POINTS = {5: 2.0, 15: 3.0, 30: 4.0, "session": 5.0}
BASELINES = ("majority", "opening_range", "vwap_side", "first_candle")


def label_direction(move_points, horizon):
    band = SIDEWAYS_BAND_POINTS[horizon]
    if move_points > band:
        return "UP"
    if move_points < -band:
        return "DOWN"
    return "SIDEWAYS"


def predict(baseline, snapshot):
    """One baseline prediction from a point-in-time snapshot dict.

    Snapshot keys (all optional except price): price, or_high, or_low,
    vwap, first_candle_open, first_candle_close, prev_direction.
    Missing inputs fail closed to SIDEWAYS, never to a guessed direction.
    """
    price = snapshot.get("price")
    if price is None:
        return "SIDEWAYS"
    if baseline == "majority":
        prev = snapshot.get("prev_direction")
        return prev if prev in ("UP", "DOWN", "SIDEWAYS") else "SIDEWAYS"
    if baseline == "opening_range":
        hi, lo = snapshot.get("or_high"), snapshot.get("or_low")
        if hi is None or lo is None:
            return "SIDEWAYS"
        if price > hi:
            return "UP"
        if price < lo:
            return "DOWN"
        return "SIDEWAYS"
    if baseline == "vwap_side":
        vwap = snapshot.get("vwap")
        if vwap is None:
            return "SIDEWAYS"
        if price > vwap:
            return "UP"
        if price < vwap:
            return "DOWN"
        return "SIDEWAYS"
    if baseline == "first_candle":
        o, c = snapshot.get("first_candle_open"), snapshot.get("first_candle_close")
        if o is None or c is None or c == o:
            return "SIDEWAYS"
        return "UP" if c > o else "DOWN"
    raise ValueError(f"unknown baseline: {baseline}")


def score(rows):
    """Score frozen-baseline predictions.

    rows: iterable of {baseline, horizon, prediction, move_points}.
    Returns per (baseline, horizon): n, accuracy, per-class counts.
    """
    out = {}
    for row in rows:
        key = (row["baseline"], row["horizon"])
        bucket = out.setdefault(key, {"n": 0, "correct": 0, "actual": {}})
        actual = label_direction(row["move_points"], row["horizon"])
        bucket["n"] += 1
        bucket["correct"] += int(row["prediction"] == actual)
        bucket["actual"][actual] = bucket["actual"].get(actual, 0) + 1
    for bucket in out.values():
        bucket["accuracy"] = round(bucket["correct"] / bucket["n"], 4) if bucket["n"] else None
    return out
