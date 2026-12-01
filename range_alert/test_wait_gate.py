"""Offline tests for the workflow start-time gate."""
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import daily_range as D  # noqa: E402
import wait_gate as G  # noqa: E402


def clock(day, hh, mm):
    t = [datetime(*map(int, day.split('-')), hh, mm, tzinfo=D.NY).astimezone(timezone.utc)]
    def sleep(s): t[0] += timedelta(seconds=s)
    return t, sleep


class GateTests(unittest.TestCase):
    def test_short_wait_then_go(self):
        t, sleep = clock('2026-12-01', 7, 0)
        self.assertTrue(G.gate('x.yml', '08:40', now_fn=lambda: t[0], sleep=sleep, relay_fn=lambda w: 1/0))
        x = t[0].astimezone(D.NY); self.assertEqual((x.hour, x.minute), (8, 40))

    def test_long_wait_relays_and_stops(self):
        t, sleep = clock('2026-12-01', 1, 0)
        relayed = []
        self.assertFalse(G.gate('x.yml', '08:40', now_fn=lambda: t[0], sleep=sleep, relay_fn=relayed.append))
        self.assertEqual(relayed, ['x.yml']); self.assertEqual(t[0].astimezone(D.NY).hour, 6)

    def test_late_start_goes_at_once_and_holiday_stops(self):
        t, sleep = clock('2026-12-01', 9, 10)
        self.assertTrue(G.gate('x.yml', '08:40', now_fn=lambda: t[0], sleep=lambda s: 1/0))
        h, _ = clock('2026-12-25', 7, 0)
        self.assertFalse(G.gate('x.yml', '08:40', now_fn=lambda: h[0], sleep=lambda s: 1/0))


if __name__ == '__main__':
    unittest.main()
