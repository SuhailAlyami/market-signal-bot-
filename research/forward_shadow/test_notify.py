import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import notify  # noqa: E402


def res(trades=(), verdict='COLLECTING (1/30)'):
    r = {'spx_sessions': ['2026-12-07', '2026-12-08']}
    for k in notify.RULES:
        r[k] = {'n': 0, 'trades': []}
    r['FVG50'] = {'n': len(trades), 'avg_R': 1.0, 'win_pct': 100, 'verdict': verdict, 'trades': list(trades)}
    return r


T = dict(day='2026-12-08', side=1, entry=6000.0, stop=5990.0, target=6010.0, exit=6010.0, R=1.0, points=9.5)


class Notify(unittest.TestCase):
    def test_nothing_to_send(self):
        self.assertEqual(notify.build(res()), '')
        self.assertEqual(notify.build(res([dict(T, day='2026-12-07')])), '')   # only older trades

    def test_unproven_trade_not_sent(self):
        self.assertEqual(notify.build(res([T])), '')

    def test_latest_trade_reported(self):
        m = notify.build(res([T], verdict='PROMOTE'))
        self.assertIn('✅ ربح', m); self.assertIn('FVG50', m); self.assertIn('ليست توصية', m)
        self.assertIn('❌ خسارة', notify.build(res([dict(T, R=-1.0, points=-10.5, exit=5990.0)], verdict='PROMOTE')))

    def test_promote_headline(self):
        self.assertIn('🎯', notify.build(res([T], verdict='PROMOTE')))

    def test_final_verdict_not_repeated_on_empty_days(self):
        self.assertEqual(notify.build(res([dict(T, day='2026-12-07')], verdict='PROMOTE')), '')


if __name__ == '__main__':
    unittest.main()
