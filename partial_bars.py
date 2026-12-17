"""Provisional sub-minute bars built from streamed last-price samples.

These bars are shadow observations only. They are sampled-last OHLC, not
exchange trade bars, and volume is deliberately unavailable. They must not
advance canonical completed-bar state, confirmation counts, cooldowns, or
TRIGGER decisions.
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone


class QuoteBarBuilder:
    def __init__(self, bar_seconds=30, max_gap_seconds=10, max_future_seconds=2):
        if bar_seconds not in (15, 30):
            raise ValueError("bar_seconds must be 15 or 30")
        if max_gap_seconds <= 0 or max_future_seconds < 0:
            raise ValueError("invalid gap/future limits")
        self.bar_seconds = bar_seconds
        self.max_gap_seconds = max_gap_seconds
        self.max_future_seconds = max_future_seconds
        self._bar = None
        self._last_sample_at = None
        self.rejected = {"stale_or_out_of_order": 0, "future": 0, "invalid_price": 0, "gap": 0}

    @staticmethod
    def _aware(value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timezone-aware datetime required")
        return value.astimezone(timezone.utc)

    def _bucket_start(self, when):
        epoch = int(when.timestamp())
        return datetime.fromtimestamp(epoch - epoch % self.bar_seconds, timezone.utc)

    def add(self, price, provider_at, received_at=None, realtime_verified=False):
        """Add one sample; return a provisional snapshot or None if rejected."""
        provider_at = self._aware(provider_at)
        received_at = self._aware(received_at or provider_at)
        try:
            price = float(price)
        except (TypeError, ValueError):
            self.rejected["invalid_price"] += 1
            return None
        if not math.isfinite(price) or price <= 0:
            self.rejected["invalid_price"] += 1
            return None
        if (provider_at - received_at).total_seconds() > self.max_future_seconds:
            self.rejected["future"] += 1
            return None
        if self._last_sample_at is not None:
            gap = (provider_at - self._last_sample_at).total_seconds()
            if gap <= 0:
                self.rejected["stale_or_out_of_order"] += 1
                return None
            if gap > self.max_gap_seconds:
                # Do not join samples across an unobserved interval into one
                # apparently continuous bar.
                self.rejected["gap"] += 1
                self._bar = None
                gap_before = True
            else:
                gap_before = False
        else:
            gap_before = False
        start = self._bucket_start(provider_at)
        if self._bar is None or self._bar["bar_start"] != start:
            self._bar = {
                "bar_start": start,
                "open": price,
                "high": price,
                "low": price,
                "close": price,
                "sample_count": 0,
                "first_provider_at": provider_at,
                "last_provider_at": provider_at,
                "last_received_at": received_at,
                "realtime_verified": bool(realtime_verified),
                "gap_before": gap_before,
            }
        bar = self._bar
        bar["high"] = max(bar["high"], price)
        bar["low"] = min(bar["low"], price)
        bar["close"] = price
        bar["sample_count"] += 1
        bar["last_provider_at"] = provider_at
        bar["last_received_at"] = received_at
        bar["realtime_verified"] = bool(bar["realtime_verified"] and realtime_verified)
        self._last_sample_at = provider_at
        return self.snapshot(received_at)

    def snapshot(self, now=None):
        if self._bar is None:
            return None
        bar = self._bar
        now = self._aware(now or bar["last_received_at"])
        end = bar["bar_start"] + timedelta(seconds=self.bar_seconds)
        elapsed = min(self.bar_seconds, max(0.0, (bar["last_provider_at"] - bar["bar_start"]).total_seconds()))
        return {
            "bar_start": bar["bar_start"].isoformat(),
            "bar_end": end.isoformat(),
            "bar_seconds": self.bar_seconds,
            "open": bar["open"], "high": bar["high"], "low": bar["low"], "close": bar["close"],
            "volume": None,
            "sample_count": bar["sample_count"],
            "first_provider_at": bar["first_provider_at"].isoformat(),
            "last_provider_at": bar["last_provider_at"].isoformat(),
            "last_received_at": bar["last_received_at"].isoformat(),
            "age_seconds": max(0.0, (now - bar["last_provider_at"]).total_seconds()),
            "elapsed_fraction": elapsed / self.bar_seconds,
            "partial": now < end,
            "provisional": True,
            "notify_eligible": False,
            "realtime_verified": bar["realtime_verified"],
            "gap_before": bar.get("gap_before", False),
            "source": "streamed last-price samples (shadow only)",
        }
