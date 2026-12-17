import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import render_breakout as R


def day_bars(day=(2026, 11, 24), break_at=40, vol=3.0):
    start = datetime(*day, 9, 30, tzinfo=R.NY).astimezone(timezone.utc)
    B = []
    for k in range(78):
        t = start + timedelta(minutes=5*k)
        o, h, l, c, v = 700, 700.2, 699.8, 700, 1000
        if k == break_at:
            h, c, v = 700.5, 700.45, 1000*vol
        if k > break_at:
            o = c = 700.6+0.1*(k-break_at); h, l = c+0.2, c-0.05
        B.append((t, o, h, l, c, v))
    return B


class BreakoutTests(unittest.TestCase):
    def test_volume_surge_break_wins_and_weak_volume_is_ignored(self):
        tr = R.trades(day_bars())
        self.assertEqual((len(tr), tr[0]['d'], tr[0]['R']), (1, 1, 1.5))
        self.assertEqual(R.trades(day_bars(vol=1.2)), [])
        self.assertEqual(R.trades(day_bars(vol=1.8)), [])   # below the 2.0x cut (raised 2026-11-27)

    def test_sent_once_capped_per_day_and_no_old_signals_after_restart(self):
        B = day_bars()
        entry_end = B[40][0] + timedelta(minutes=5)
        sent = []
        with tempfile.TemporaryDirectory() as d:
            st = R.State(os.path.join(d, 's.json'))
            for m in range(0, 30):
                R.check(entry_end + timedelta(minutes=m), st, lambda t: sent.append(t) or True, fetch=lambda now: B)
            self.assertEqual(len(sent), 1)
            st2 = R.State(os.path.join(d, 's.json'))            # restart: state reloaded, nothing resent
            R.check(entry_end + timedelta(minutes=3), st2, lambda t: sent.append(t) or True, fetch=lambda now: B)
            self.assertEqual(len(sent), 1)
        self.assertIn('للمراقبة فقط', sent[0]); self.assertIn('لأعلى', sent[0]); self.assertIn('إلغاء مرجعي', sent[0]); self.assertIn('هدف مرجعي', sent[0]); self.assertIn('delayed/unverified', sent[0])

    def test_holiday_and_outside_hours_do_nothing(self):
        boom = lambda now: (_ for _ in ()).throw(AssertionError('must not fetch'))
        st = R.State('/nonexistent/x.json')
        self.assertEqual(R.check(datetime(2026, 11, 26, 16, 0, tzinfo=timezone.utc), st, print, fetch=boom), 0)
        self.assertEqual(R.check(datetime(2026, 11, 24, 13, 0, tzinfo=timezone.utc), st, print, fetch=boom), 0)

    def test_session_loop_sends_live_signal_once_and_stops_after_last_entry(self):
        B = day_bars()
        t = [datetime(2026, 11, 24, 11, 0, tzinfo=R.NY).astimezone(timezone.utc)]
        def now_fn(): return t[0]
        def sleep(s): t[0] += timedelta(seconds=s)
        def fetch(now): return [b for b in B if b[0] + timedelta(minutes=5) <= now]
        sent = []
        with tempfile.TemporaryDirectory() as d:
            os.environ['HUNTER_STATE_DIR'] = d
            n = R.run_session(send=lambda m: sent.append(m) or True, now_fn=now_fn, sleep=sleep, fetch=fetch)
        self.assertEqual((n, len(sent)), (1, 1))
        self.assertGreaterEqual(t[0].astimezone(R.NY).hour*60 + t[0].astimezone(R.NY).minute, 15*60+40)

    def test_session_loop_exits_on_holiday_and_outside_start_window(self):
        boom = lambda now: (_ for _ in ()).throw(AssertionError('must not fetch'))
        hol = lambda: datetime(2026, 11, 26, 16, 0, tzinfo=timezone.utc)
        early = lambda: datetime(2026, 11, 24, 14, 30, tzinfo=timezone.utc)   # 09:30 NY: before the start window
        late = lambda: datetime(2026, 11, 24, 20, 10, tzinfo=timezone.utc)    # 15:10 NY: after the start window
        self.assertEqual(R.run_session(send=print, now_fn=hol, sleep=None, fetch=boom), 0)
        self.assertEqual(R.run_session(send=print, now_fn=early, sleep=None, fetch=boom), 0)
        self.assertEqual(R.run_session(send=print, now_fn=late, sleep=None, fetch=boom), 0)

    def test_early_start_waits_until_0945_then_relays(self):
        t = [datetime(2026, 11, 30, 6, 30, tzinfo=R.NY).astimezone(timezone.utc)]
        def sleep(s): t[0] += timedelta(seconds=s)
        boom = lambda *a: (_ for _ in ()).throw(AssertionError('must not fetch or send'))
        relayed = []
        self.assertEqual(R.run_session(send=boom, now_fn=lambda: t[0], sleep=sleep, fetch=boom,
                                       relay_fn=lambda: relayed.append(1)), 0)
        x = t[0].astimezone(R.NY)
        self.assertEqual((relayed, x.hour, x.minute), ([1], 9, 45))

    def test_late_github_start_still_runs_the_session(self):
        B = day_bars()
        t = [datetime(2026, 11, 24, 13, 20, tzinfo=R.NY).astimezone(timezone.utc)]   # job started 2.5 h late
        def now_fn(): return t[0]
        def sleep(s): t[0] += timedelta(seconds=s)
        def fetch(now): return [b for b in B if b[0] + timedelta(minutes=5) <= now]
        with tempfile.TemporaryDirectory() as d:
            os.environ['HUNTER_STATE_DIR'] = d
            R.run_session(send=lambda m: True, now_fn=now_fn, sleep=sleep, fetch=fetch)
        self.assertGreaterEqual(t[0].astimezone(R.NY).hour*60 + t[0].astimezone(R.NY).minute, 15*60+40)


if __name__ == '__main__':
    unittest.main()
