"""Boundary-aligned polling helpers.

The goal is lower decision delay without increasing provider request rate:
start a cycle shortly after a bar boundary instead of at an arbitrary phase.
The offset is a local scheduling assumption, not a provider latency claim;
operators should measure bar receipt times and adjust it in shadow mode.
"""
from __future__ import annotations

import math
import os
from datetime import datetime, timezone

DEFAULT_OFFSET_SECONDS = 2.0
MIN_OVERRUN_GAP_SECONDS = 5.0


def parse_poll_seconds(name, default=60, minimum=60, maximum=3600):
    """Parse a bounded poll interval; invalid values fail to the safe default."""
    if not all(math.isfinite(x) for x in (default, minimum, maximum)) or minimum > maximum:
        raise ValueError("invalid poll bounds")
    try:
        value = int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default
    return min(maximum, max(minimum, value))


def _epoch(now):
    if isinstance(now, (int, float)) and not isinstance(now, bool):
        if not math.isfinite(now):
            raise ValueError("finite timestamp required")
        return float(now)
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("timezone-aware datetime required")
    return now.timestamp()


def seconds_until_boundary(now, interval=60, offset=DEFAULT_OFFSET_SECONDS):
    """Seconds until the next interval boundary plus ``offset``.

    Boundaries are Unix-epoch aligned, so a 60-second interval targets
    ``:02`` of each minute and a 30-second interval targets ``:02``/``:32``.
    A time exactly at the target schedules the following boundary, avoiding
    a zero-delay busy loop.
    """
    if not math.isfinite(interval) or interval <= 0:
        raise ValueError("interval must be positive")
    if not math.isfinite(offset) or not 0 <= offset < interval:
        raise ValueError("offset must be within the interval")
    phase = (_epoch(now) - offset) % interval
    delay = interval - phase
    return delay if delay > 1e-9 else float(interval)


def aligned_poll_delay(now, interval=60, elapsed=0.0,
                       offset=DEFAULT_OFFSET_SECONDS,
                       min_gap=MIN_OVERRUN_GAP_SECONDS):
    """Delay after a cycle, aligned to a boundary with an overrun gap.

    ``now`` is the wall-clock time after the cycle. If collection overran,
    wait at least ``min_gap`` before another provider cycle; never burst to
    catch up missed boundaries.
    """
    if not all(math.isfinite(x) for x in (elapsed, min_gap)) or min_gap < 0:
        raise ValueError("finite elapsed/min_gap required")
    delay = seconds_until_boundary(now, interval, offset)
    if elapsed >= interval:
        delay = max(delay, min_gap)
    return delay


def start_to_start_delay(interval, elapsed, min_gap=MIN_OVERRUN_GAP_SECONDS):
    """Non-aligned start-to-start delay with a minimum post-overrun gap."""
    if not all(math.isfinite(x) for x in (interval, elapsed, min_gap)) or interval <= 0 or min_gap < 0:
        raise ValueError("finite positive interval required")
    return max(min_gap, interval - max(0.0, elapsed))


def utc_now():
    return datetime.now(timezone.utc)
