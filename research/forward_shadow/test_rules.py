import os, sys, unittest
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rules, run  # noqa: E402

NY = ZoneInfo('America/New_York')


def minutes(bars15):
    """15m (o,h,l,c) list starting 09:30 -> minute dict: first minute opens, one minute holds h/l, last closes."""
    m = {}
    for n, (o, h, l, c) in enumerate(bars15):
        s = 570+15*n
        for q in range(15):
            m[s+q] = (o, o, o, o)
        m[s] = (o, h, l, o); m[s+14] = (o, o, o, c)
    return m


FLAT = [(100, 101, 99, 100)]*26


def minutes5(bars5):
    """5m (o,h,l,c) list starting 09:30 -> minute dict (same layout as minutes())."""
    m = {}
    for n, (o, h, l, c) in enumerate(bars5):
        s = 570+5*n
        for q in range(5):
            m[s+q] = (o, o, o, o)
        m[s] = (o, h, l, o); m[s+4] = (o, o, o, c)
    return m


FLAT5 = [(100, 100.5, 99.5, 100)]*78


class Rules(unittest.TestCase):
    def test_flat_market_has_no_trades(self):
        m = minutes(FLAT)
        self.assertEqual(rules.engulf('d', m), [])
        self.assertEqual(rules.fvg50('d', m), [])

    def test_engulf_long_hits_target(self):
        b = list(FLAT)
        b[6] = (99.5, 102.5, 97, 102)        # sweeps the 5-bar low, closes above the previous high
        b[7] = (102, 102, 99.5, 100)         # fills the 50% limit (99.75)
        b[8] = (100, 105, 100, 104)          # reaches 1.5R target 103.875
        t = rules.engulf('d', minutes(b))
        self.assertEqual(len(t), 1); self.assertEqual(t[0]['side'], 1)
        self.assertEqual(t[0]['entry'], 99.75); self.assertEqual(t[0]['stop'], 97); self.assertEqual(t[0]['R'], 1.5)

    def test_engulf_not_before_10(self):
        b = list(FLAT); b[1] = (99.5, 102.5, 97, 102)
        self.assertEqual(rules.engulf('d', minutes(b)), [])

    def test_fvg_long_rejection_entry(self):
        b = list(FLAT)
        b[4] = (100, 101, 99, 101)           # a: high 101
        b[5] = (101, 106, 101, 105)          # b: impulse, high 106
        b[6] = (105, 106, 103, 105.5)        # c: low 103 > a high 101 (gap 101-103), closes inside b's wick
        b[7] = (105, 105, 101.8, 103)        # touches 50% (102) and closes... bearish -> no entry yet
        b[8] = (103, 103.5, 101.9, 103.4)    # touches 50%, closes bullish -> entry 103.4, stop 101, target 106
        b[9] = (103.4, 106.2, 103, 106)
        t = rules.fvg50('d', minutes(b))
        self.assertEqual(len(t), 1); self.assertEqual((t[0]['entry'], t[0]['stop'], t[0]['target'], t[0]['exit']),
                                                      (103.4, 101, 106, 106))

    def lrun_day(self, fill_bar):
        b = list(FLAT5)
        b[10] = (100, 100.6, 99.6, 100.5)      # a: high 100.6, low 99.6
        b[11] = (100.5, 103, 100.5, 102.8)     # first close above the prior-day high 101
        b[12] = (102.8, 103.5, 101.6, 103.2)   # c: low 101.6 -> gap 100.6-101.6 contains 101
        b[13] = fill_bar
        b[14:] = [(103.2, 103.3, 103.1, 103.2)]*(78-14)
        return rules.lrun('d', minutes5(b), minutes(FLAT))

    def test_lrun_long_hits_target(self):
        t = self.lrun_day((103.2, 103.3, 101.0, 101.5))
        self.assertEqual(len(t), 1); self.assertEqual(t[0]['side'], 1)
        self.assertEqual((t[0]['entry'], t[0]['stop'], t[0]['target'], t[0]['exit'], t[0]['R']),
                         (101.1, 99.6, 102.6, 102.6, 1.0))

    def test_lrun_stop_in_fill_minute_is_a_loss(self):
        t = self.lrun_day((103.2, 103.3, 99.0, 101.5))
        self.assertEqual(t[0]['exit'], 99.6); self.assertEqual(t[0]['R'], -1.0)

    def test_lrun_no_fvg_no_trade(self):
        b = list(FLAT5); b[11] = (100, 103, 99.8, 102.8); b[12] = (102.8, 103.5, 100.2, 103)
        self.assertEqual(rules.lrun('d', minutes5(b), minutes(FLAT)), [])
        self.assertEqual(rules.lrun('d', minutes5(FLAT5), minutes(FLAT)), [])

    def expvix_day(self, vix_close):
        b = list(FLAT5)
        b[14] = (100, 104, 100, 103.8)            # 10:40 bar: up-break, range 4 >= 2x mean 1.0
        b[15:21] = [(103.8, 106.2, 103.8, 106)]*6  # SPX keeps rising for 30 min
        v = [(20, 20.1, 19.9, 20)]*78; v[14] = (20, 20.1, vix_close-0.1, vix_close)
        return rules.expvix('d', minutes5(b), minutes5(v), 15.0)

    def test_expvix_up_break_with_falling_vix(self):
        t = self.expvix_day(19.5)
        self.assertEqual(len(t), 1); self.assertEqual(t[0]['side'], 1); self.assertGreater(t[0]['points'], 0)
        self.assertGreater(t[0]['premium'], 0.3)

    def test_expvix_needs_vix_against_the_break(self):
        self.assertEqual(self.expvix_day(20.5), [])
        self.assertEqual(rules.expvix('d', minutes5(FLAT5), {}, 15.0), [])

    def test_summary_verdicts(self):
        self.assertEqual(run.summary([])['n'], 0)
        # Gross R alone can no longer promote: promotion trades must be dated
        # on/after the evaluation amendment, span >=10 sessions, and survive
        # the extra 1-point cost stress in session-cluster bootstrap.
        tr = [dict(day=f'2026-12-{18+i//3:02d}', R=1.0, points=5.0,
                   entry=100.0, stop=95.0) for i in range(30)]
        result = run.summary(tr)
        self.assertEqual(result['verdict'], 'PROMOTE')
        self.assertEqual(result['promotion_eligible_n'], 30)
        self.assertGreater(result['net_R_session_cluster_ci95'][0], 0)
        legacy = [dict(day='2026-12-10', R=1.0, points=5.0, entry=100.0, stop=95.0)]*30
        self.assertEqual(run.summary(legacy)['legacy_gross_verdict'], 'PROMOTE')
        self.assertTrue(run.summary(legacy)['verdict'].startswith('COLLECTING'))
        tr = [dict(day=f'2026-12-{18+i//3:02d}', R=1.0 if i % 2 == 0 else -1.0,
                   points=5.0 if i % 2 == 0 else -5.0, entry=100.0, stop=95.0)
              for i in range(30)]
        self.assertEqual(run.summary(tr)['verdict'], 'DROP')
        self.assertTrue(run.summary(tr[:4])['verdict'].startswith('COLLECTING'))

    def test_asia_bias_long(self):
        bars = []
        def add(h, mi, o, hi, lo, c, day=1):
            bars.append((datetime(2026, 12, day, h, mi, tzinfo=NY), o, hi, lo, c))
        for k in range(16):                          # Asia 18:00-22:00 on Dec 1: green
            add(18+k//4, 15*(k % 4), 100+k*0.1, 100.2+k*0.1, 99.9+k*0.1, 100.1+k*0.1)
        # 06:00 candle on Dec 2: opens 102, dips to 100 (below open), then closes above the swing high
        seq = [(102, 102.2, 101, 101.2), (101.2, 101.4, 100.5, 100.6), (100.6, 100.8, 100, 100.3),
               (100.3, 102.5, 100.2, 102.4), (102.4, 108, 102.3, 107.9)]
        for n, v in enumerate(seq):
            add(6, 0, *v, day=2); bars[-1] = (datetime(2026, 12, 2, 6+n//4, 15*(n % 4), tzinfo=NY), *v)
        for n in range(16):
            bars.append((datetime(2026, 12, 2, 10+n//4, 15*(n % 4), tzinfo=NY), 106, 106.2, 105.8, 106))
        t = rules.asia4h(bars)
        self.assertEqual(len(t), 1); self.assertEqual(t[0]['side'], 1); self.assertEqual(t[0]['stop'], 100)
        self.assertEqual(t[0]['entry'], 102.4); self.assertEqual(t[0]['exit'], t[0]['target'])


if __name__ == '__main__':
    unittest.main()
