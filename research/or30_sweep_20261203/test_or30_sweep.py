"""Offline tests for or30_sweep.signal on synthetic sessions (no network)."""
import os
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from or30_sweep import signal  # noqa: E402

NY = ZoneInfo('America/New_York')


def session(bars):
    t0 = datetime(2026, 11, 24, 9, 30, tzinfo=NY).astimezone(timezone.utc)
    return [(t0+timedelta(minutes=5*i), *b) for i, b in enumerate(bars)]


OPEN = [(7200, 7215, 7195, 7210)]*3 + [(7210, 7230, 7200, 7225)]*3   # range 7195-7230, width 0.49 %


def test_put_after_sweep_and_cisd():
    s = signal(session(OPEN + [(7220, 7228, 7218, 7226), (7226, 7240, 7224, 7238), (7236, 7238, 7212, 7215)]))
    assert s['d'] == -1 and s['e'] == 7215 and s['stop'] == 7240 and s['tgt'] == 7165


def test_narrow_range_no_trade():
    narrow = [(7200, 7205, 7199, 7203)]*6
    assert signal(session(narrow + [(7203, 7210, 7200, 7201)])) is None


def test_sweep_without_cisd_no_trade():
    # reclaim bar closes back inside but not below the last bullish open
    s = signal(session(OPEN + [(7228, 7240, 7226, 7229)]))
    assert s is None


def test_waits_before_decision():
    assert signal(session(OPEN[:4])) == 'wait'
    assert signal(session(OPEN + [(7210, 7220, 7205, 7215)])) == 'wait'
