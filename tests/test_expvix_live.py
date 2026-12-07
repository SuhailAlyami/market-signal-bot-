import os, sys, tempfile, unittest
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import expvix_live as X  # noqa: E402
from render_breakout import State  # noqa: E402

NY = ZoneInfo('America/New_York')
DAY = datetime(2026, 12, 8, tzinfo=NY)


def bars(rows):
    out = {}
    for n, v in enumerate(rows):
        k = 570+5*n; t = (DAY+timedelta(minutes=k)).astimezone(timezone.utc)
        out[k] = (t, *v)
    return out


FLAT = [(100, 100.5, 99.5, 100)]*20


def day(vix_close, n_bars=15):
    s = list(FLAT); s[14] = (100, 104, 100, 103.8)       # 10:40 up-break, range 4 >= 2x mean 1
    v = [(20, 20.1, 19.9, 20)]*20; v[14] = (20, 20.1, vix_close-0.1, vix_close)
    return bars(s[:n_bars]), bars(v[:n_bars])


class ExpvixLive(unittest.TestCase):
    def test_signal_with_vix_against(self):
        s = X.signals(*day(19.5))
        self.assertEqual(len(s), 1); self.assertEqual(s[0]['side'], 1); self.assertEqual(s[0]['invalid'], 100)

    def test_no_signal_when_vix_agrees(self):
        self.assertEqual(X.signals(*day(20.5)), [])

    def test_check_sends_once_and_only_fresh(self):
        spx, vix = day(19.5)
        fetch = lambda sym, now: spx if sym == '^GSPC' else vix   # noqa: E731
        sent = []
        with tempfile.TemporaryDirectory() as d:
            st = State(os.path.join(d, 's.json'))
            now = (DAY+timedelta(minutes=10*60+47)).astimezone(timezone.utc)   # bar 10:40-10:45 done 2 min ago
            self.assertEqual(X.check(now, st, lambda m: sent.append(m) or True, fetch), 1)
            self.assertEqual(X.check(now, st, lambda m: sent.append(m) or True, fetch), 0)   # dedupe
            late = now+timedelta(minutes=20)
            st2 = State(os.path.join(d, 's2.json'))
            self.assertEqual(X.check(late, st2, lambda m: sent.append(m) or True, fetch), 0)  # stale
        self.assertIn('EXPVIX', sent[0]); self.assertIn('غير مثبت', sent[0]); self.assertIn('CALL', sent[0])
        self.assertNotIn('strike', sent[0].lower())


if __name__ == '__main__':
    unittest.main()
