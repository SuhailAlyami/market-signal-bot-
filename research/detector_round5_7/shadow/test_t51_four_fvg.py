import unittest

import t51_four_fvg


class TestT51FourFvg(unittest.TestCase):
    def test_frozen_gate(self):
        cfg = t51_four_fvg.load_config()
        self.assertEqual(cfg['candidate'], 't51_four_fvg')
        self.assertEqual(cfg['count_from_session_after'], '2026-12-23')
        self.assertEqual(cfg['gate']['min_trades'], 50)
        self.assertEqual(cfg['gate']['min_success_rate_net_2'], 0.64)
        self.assertFalse(cfg['orders_enabled'])
        self.assertEqual(cfg['status'], 'NOT_READY')
        self.assertEqual(cfg['historical_test']['trades'], 5)
        self.assertEqual(cfg['historical_test']['successes'], 4)

    def test_summary_empty(self):
        s = t51_four_fvg.summarize([], [])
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
        s = t51_four_fvg.summarize([], outs)
        self.assertTrue(s['gate_judged'])
        self.assertAlmostEqual(s['success_rate_net_2'], 0.7)
        self.assertGreater(s['mean_net_2'], 0)
        self.assertTrue(s['gate_pass'])


if __name__ == '__main__':
    unittest.main()
