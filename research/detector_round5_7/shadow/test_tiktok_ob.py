import unittest

import pandas as pd

import tiktok_ob


class TestTikTokOB(unittest.TestCase):
    def test_frozen_gate(self):
        cfg = tiktok_ob.load_config()
        self.assertEqual(cfg['candidate'], 'tiktok_3tf_order_block')
        self.assertEqual(cfg['count_from_session_after'], '2026-12-19')
        self.assertEqual(cfg['gate']['min_trades'], 50)
        self.assertEqual(cfg['gate']['min_success_rate_net_2'], 0.64)
        self.assertEqual(cfg['rules']['target_r'], 2.0)
        self.assertFalse(cfg['orders_enabled'])
        self.assertEqual(cfg['status'], 'NOT_READY')

    def test_summary_empty(self):
        s = tiktok_ob.summarize([], [])
        self.assertEqual(s['signals'], 0)
        self.assertEqual(s['matured'], 0)
        self.assertFalse(s['gate_judged'])
        self.assertFalse(s['gate_pass'])
        self.assertEqual(s['status'], 'NOT_READY')

    def test_gate_at_50(self):
        outs = [{'gross_points': 10.0, 'session_date': f'2027-01-{i % 28 + 1:02d}'}
                for i in range(40)]
        outs += [{'gross_points': -5.0, 'session_date': f'2027-02-{i % 28 + 1:02d}'}
                 for i in range(10)]
        s = tiktok_ob.summarize([], outs)
        self.assertTrue(s['gate_judged'])
        self.assertAlmostEqual(s['success_rate_net_2'], 0.8)
        self.assertGreater(s['mean_net_2'], 0)
        self.assertTrue(s['gate_pass'])

    def test_outcome_time_exit_waits_for_window(self):
        idx = pd.date_range('2026-12-21 15:05', periods=3, freq='5min',
                            tz='UTC')
        df = pd.DataFrame({'open': [100.0, 100.1, 100.2],
                           'high': [100.2, 100.3, 100.4],
                           'low': [99.9, 100.0, 100.1],
                           'close': [100.1, 100.2, 100.3]}, index=idx)
        sig = {'decision_ts': '2026-12-21T15:00:00+00:00',
               'session_date': '2026-12-21', 'side': 1,
               'zone_hi': 99.5, 'zone_lo': 99.0}
        self.assertIsNone(tiktok_ob.outcome(df, sig))


if __name__ == '__main__':
    unittest.main()
