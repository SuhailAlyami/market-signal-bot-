"""Fail-closed SPX 0DTE quote selection. Research only; no broker orders.

The caller must supply *verified real-time* quotes from a licensed feed.
This module never synthesizes prices, expiry, or strike from index candles.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from math import isfinite
from zoneinfo import ZoneInfo
from option_risk_context import VolatilityObservation, compare_volatility, long_option_context

NY = ZoneInfo("America/New_York")


@dataclass(frozen=True)
class OptionQuote:
    symbol: str
    expiry: str
    right: str
    strike: float
    bid: float
    ask: float
    quote_time: datetime
    source: str
    live_verified: bool
    multiplier: int = 100
    contract_id: int | None = None
    trading_class: str | None = None
    exchange: str | None = None
    bid_size: float | None = None
    ask_size: float | None = None
    size_status: str = "not_provided"
    quote_time_kind: str = "provider_bid_ask"
    bid_received_at: datetime | None = None
    ask_received_at: datetime | None = None
    received_at: datetime | None = None
    feed_status: str | None = None
    market_data_type: int | None = None
    implied_volatility: VolatilityObservation | None = None
    realized_volatility: VolatilityObservation | None = None


@dataclass(frozen=True)
class Candidate:
    symbol: str
    expiry: str
    right: str
    strike: float
    bid: float
    ask: float
    mid: float
    spread_pct: float
    spread_points: float
    underlying: float
    observed_at: str
    source: str
    contract_id: int | None = None
    trading_class: str | None = None
    exchange: str | None = None
    bid_size: float | None = None
    ask_size: float | None = None
    size_status: str = "not_provided"
    quote_time_kind: str = "provider_bid_ask"
    bid_received_at: str | None = None
    ask_received_at: str | None = None
    received_at: str | None = None
    quote_age_seconds: float | None = None
    feed_status: str | None = None
    market_data_type: int | None = None
    research_only: bool = True
    risk_context: dict | None = None


def select_spx_0dte(
    quotes: list[OptionQuote],
    *,
    direction: str,
    underlying: float,
    underlying_time: datetime,
    now: datetime,
    underlying_live_verified: bool,
    max_age_seconds: float = 10,
    max_spread_pct: float = 0.10,
    max_spread_points: float = 0.75,
    max_moneyness_pct: float = 0.01,
    max_moneyness_points: float = 25.0,
) -> Candidate | None:
    """Select nearest liquid ATM option; None means NOT READY, not 'no trade'.

    All clocks must be aware. Underlying and option quotes must be fresh and
    explicitly verified live by the feed adapter. No synthetic quotes.
    """
    if direction not in ("CALL", "PUT"):
        raise ValueError("direction must be CALL or PUT")
    if now.tzinfo is None or underlying_time.tzinfo is None:
        raise ValueError("timezone-aware clocks required")
    if (not isfinite(max_age_seconds) or max_age_seconds <= 0
        or not isfinite(max_spread_pct) or not isfinite(max_spread_points)
        or not isfinite(max_moneyness_pct)
        or not 0 < max_spread_pct < 1 or max_spread_points <= 0
        or not isfinite(max_moneyness_points) or max_moneyness_points <= 0
        or not 0 < max_moneyness_pct < 1):
        raise ValueError("invalid selection thresholds")
    if not underlying_live_verified or not isfinite(underlying) or underlying <= 0:
        return None
    age = (now - underlying_time).total_seconds()
    if not 0 <= age <= max_age_seconds:
        return None
    date = now.astimezone(NY).date().isoformat()
    right = "C" if direction == "CALL" else "P"
    accepted = []
    for q in quotes:
        if q.symbol != "SPX" or q.expiry != date or q.right != right:
            continue
        if (not q.live_verified or not isinstance(q.source, str)
            or not q.source.strip() or q.quote_time.tzinfo is None):
            continue
        age = (now - q.quote_time).total_seconds()
        if not 0 <= age <= max_age_seconds:
            continue
        if q.multiplier != 100 or not all(isfinite(x) for x in (q.strike, q.bid, q.ask)):
            continue
        if q.contract_id is not None and (not isinstance(q.contract_id, int)
                or isinstance(q.contract_id, bool) or q.contract_id <= 0):
            continue
        # Sizes are recorded when the feed actually provides them; absence
        # is explicit and never synthesized.  Malformed sizes fail closed.
        if any(size is not None and (not isinstance(size, (int, float))
                or isinstance(size, bool) or not isfinite(float(size)) or float(size) < 0)
                for size in (q.bid_size, q.ask_size)):
            continue
        if q.bid_received_at is not None and q.ask_received_at is not None:
            if q.bid_received_at.tzinfo is None or q.ask_received_at.tzinfo is None:
                continue
            # A stale side paired with a fresh side is not a synchronous book.
            if abs((q.bid_received_at - q.ask_received_at).total_seconds()) > max_age_seconds:
                continue
        if q.strike <= 0 or q.bid <= 0 or q.ask < q.bid:
            continue
        if (abs(q.strike / underlying - 1) > max_moneyness_pct
                or abs(q.strike - underlying) > max_moneyness_points):
            continue
        mid = (q.bid + q.ask) / 2
        spread = (q.ask - q.bid) / mid
        # Both relative and absolute spread matter: a cheap far-OTM quote can
        # pass a point cap while losing most of its premium crossing the book,
        # and an expensive ATM quote can pass a percentage cap while costing
        # more than the underlying move the detector is trying to capture.
        if spread > max_spread_pct or q.ask - q.bid > max_spread_points:
            continue
        accepted.append((abs(q.strike - underlying), spread, -q.bid, q))
    if not accepted:
        return None
    q = min(accepted, key=lambda item: item[:3])[3]
    context = long_option_context(right=q.right, strike=q.strike, underlying=underlying, ask=q.ask)
    if all(v is None or v.underlying == q.symbol for v in (q.implied_volatility, q.realized_volatility)):
        context["volatility_comparison"] = compare_volatility(
            q.implied_volatility, q.realized_volatility, now=now, max_age_seconds=max_age_seconds)
    return Candidate(
        symbol=q.symbol, expiry=q.expiry, right=q.right, strike=q.strike,
        bid=q.bid, ask=q.ask, mid=round((q.bid + q.ask) / 2, 4),
        spread_pct=round((q.ask - q.bid) / ((q.bid + q.ask) / 2), 4),
        spread_points=round(q.ask - q.bid, 4),
        underlying=underlying, observed_at=q.quote_time.isoformat(), source=q.source,
        contract_id=q.contract_id, trading_class=q.trading_class, exchange=q.exchange,
        bid_size=float(q.bid_size) if q.bid_size is not None else None,
        ask_size=float(q.ask_size) if q.ask_size is not None else None,
        size_status=q.size_status, quote_time_kind=q.quote_time_kind,
        bid_received_at=q.bid_received_at.isoformat() if q.bid_received_at else None,
        ask_received_at=q.ask_received_at.isoformat() if q.ask_received_at else None,
        received_at=q.received_at.isoformat() if q.received_at else None,
        quote_age_seconds=(now - q.quote_time).total_seconds(),
        feed_status=q.feed_status, market_data_type=q.market_data_type,
        risk_context=context,
    )

