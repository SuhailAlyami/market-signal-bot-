"""Fail-closed SPXW quote validation for forward Shadow measurement.

This module does not fetch data and contains no credentials. A lawful,
entitled source adapter may pass normalized quotes here. Indicative,
delayed, stale, crossed, or excessively wide quotes are censored rather
than treated as executable prices.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from math import isfinite


@dataclass(frozen=True)
class QuotePolicy:
    max_age_seconds: float = 10.0
    max_spread_points: float = 0.75
    max_spread_fraction_of_mid: float = 0.10
    require_sizes: bool = True
    allowed_feed_types: tuple[str, ...] = ("live",)


def _parse_time(value):
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str):
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    else:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(timezone.utc)


def validate_quote(quote: dict, received_at, policy: QuotePolicy = QuotePolicy()) -> dict:
    """Return a normalized quote plus eligibility/censor reasons.

    Required fields: source, feed_type, symbol, expiry, strike, right,
    bid, ask, bid_size, ask_size, quote_timestamp. ``received_at`` is the
    collector receipt time. No price is invented or repaired.
    """
    received = _parse_time(received_at)
    quoted = _parse_time(quote.get("quote_timestamp"))
    reasons = []
    if received is None:
        reasons.append("invalid_received_at")
    if quoted is None:
        reasons.append("missing_or_invalid_quote_timestamp")
    age = None
    if received is not None and quoted is not None:
        age = (received - quoted).total_seconds()
        if age < -2:
            reasons.append("quote_timestamp_in_future")
        elif age > policy.max_age_seconds:
            reasons.append("stale_quote")

    if quote.get("feed_type") not in policy.allowed_feed_types:
        reasons.append("feed_not_live_entitled")
    for field in ("source", "symbol", "expiry", "right"):
        if not quote.get(field):
            reasons.append(f"missing_{field}")
    if quote.get("right") not in ("C", "P", "call", "put"):
        reasons.append("invalid_right")

    try:
        bid = float(quote["bid"])
        ask = float(quote["ask"])
        strike = float(quote["strike"])
    except (KeyError, TypeError, ValueError):
        bid = ask = strike = float("nan")
        reasons.append("missing_or_invalid_price_or_strike")
    if not all(isfinite(x) for x in (bid, ask, strike)):
        reasons.append("non_finite_price_or_strike")
    if bid < 0 or ask <= 0 or strike <= 0:
        reasons.append("non_positive_price_or_strike")
    if ask <= bid:
        reasons.append("crossed_or_locked_market")

    spread = ask - bid if isfinite(bid) and isfinite(ask) else None
    mid = (ask + bid) / 2 if spread is not None else None
    if spread is not None and spread > policy.max_spread_points:
        reasons.append("spread_too_wide_points")
    if mid and mid > 0 and spread / mid > policy.max_spread_fraction_of_mid:
        reasons.append("spread_too_wide_fraction")

    if policy.require_sizes:
        for field in ("bid_size", "ask_size"):
            try:
                if float(quote[field]) <= 0:
                    reasons.append(f"non_positive_{field}")
            except (KeyError, TypeError, ValueError):
                reasons.append(f"missing_{field}")

    return {
        **quote,
        "received_at": received.isoformat() if received else None,
        "quote_age_seconds": age,
        "spread_points": spread,
        "mid": mid,
        "eligible_forward": not reasons,
        "censor_reasons": sorted(set(reasons)),
    }


def shadow_option_result(entry_quote: dict, exit_quote: dict, contracts: int = 1,
                         fees_per_contract_round_trip: float = 0.0) -> dict:
    """Measure entry at ask and exit at bid; censor if either is ineligible."""
    if not entry_quote.get("eligible_forward") or not exit_quote.get("eligible_forward"):
        return {"status": "censored", "pnl_usd": None,
                "entry_reasons": entry_quote.get("censor_reasons", []),
                "exit_reasons": exit_quote.get("censor_reasons", [])}
    identity = ("symbol", "expiry", "strike", "right", "source")
    if any(entry_quote.get(k) != exit_quote.get(k) for k in identity):
        return {"status": "censored", "pnl_usd": None,
                "entry_reasons": ["contract_or_source_mismatch"], "exit_reasons": []}
    pnl = (float(exit_quote["bid"]) - float(entry_quote["ask"])) * 100 * contracts
    pnl -= fees_per_contract_round_trip * contracts
    return {"status": "measured", "pnl_usd": pnl,
            "entry_ask": entry_quote["ask"], "exit_bid": exit_quote["bid"]}
