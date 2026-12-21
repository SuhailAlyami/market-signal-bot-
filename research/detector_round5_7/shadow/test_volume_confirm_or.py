import unittest

import pandas as pd

import volume_confirm_or as vc


class TestVolumeConfirmOR(unittest.TestCase):
    def test_frozen_gate(self):
        cfg = vc.load_config()
        self.assertEqual(cfg['candidate'], 'volume_confirm_or')
        self.assertEqual(cfg['count_from_session_after'], '2026-12-21')
        self.assertEqual(cfg['gate']['min_trades'], 50)
        self.assertEqual(cfg['gate']['min_success_rate_net_2'], 0.60)
        self.assertEqual(cfg['rules']['volume_confirm'].split('>=')[1].strip()
                         .startswith('1.3x'), True)
        self.assertFalse(cfg['orders_enabled'])
        self.assertEqual(cfg['status'], 'NOT_READY')
        self.assertEqual(cfg['historical_test']['trades'], 91)

    def test_summary_empty(self):
        s = vc.summarize([], [])
        self.assertEqual(s['signals'], 0)
        self.assertEqual(s['matured'], 0)
        self.assertFalse(s['gate_judged'])
        self.assertFalse(s['gate_pass'])
        self.assertEqual(s['status'], 'NOT_READY')

    def test_gate_at_50(self):
        outs = [{'gross_points': 20.0, 'session_date': f'2027-01-{i % 28 + 1:02d}'}
                for i in range(35)]
        outs += [{'gross_points': -5.0, 'session_date': f'2027-02-{i % 28 + 1:02d}'}
                 for i in range(15)]
        s = vc.summarize([], outs)
        self.assertTrue(s['gate_judged'])
        self.assertAlmostEqual(s['success_rate_net_2'], 0.7)
        self.assertGreater(s['mean_net_2'], 0)
        self.assertTrue(s['gate_pass'])

    def test_outcome_time_exit_waits_for_last_bar(self):
        # Signal bar ends 11:30 NY (16:30 UTC); only entry bar present.
        idx = pd.DatetimeIndex(['2026-12-22 17:30:00+00:00'])
        df = pd.DataFrame({'open': [100.0], 'high': [100.4],
                           'low': [99.8], 'close': [100.2]}, index=idx)
        sig = {'decision_ts': '2026-12-22T16:30:00+00:00',
               'session_date': '2026-12-22', 'side': 1,
               'target': 110.0, 'stop': 95.0}
        self.assertIsNone(vc.outcome(df, sig))

    def test_outcome_invalid_entry_censored(self):
        idx = pd.DatetimeIndex(['2026-12-22 17:30:00+00:00'])
        df = pd.DataFrame({'open': [111.0], 'high': [111.4],
                           'low': [110.8], 'close': [111.2]}, index=idx)
        sig = {'decision_ts': '2026-12-22T16:30:00+00:00',
               'session_date': '2026-12-22', 'side': 1,
               'target': 110.0, 'stop': 95.0}
        out = vc.outcome(df, sig)
        self.assertTrue(out['invalid_entry'])
        self.assertIsNone(out['gross_points'])


if __name__ == '__main__':
    unittest.main()
