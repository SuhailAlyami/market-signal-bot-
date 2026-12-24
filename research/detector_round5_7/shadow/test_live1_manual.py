import unittest

import live1_manual


class TestLive1Manual(unittest.TestCase):
    def test_frozen_gate(self):
        cfg = live1_manual.load_config()
        self.assertEqual(cfg['candidate'], 'live1_manual')
        self.assertEqual(cfg['count_from_session_after'], '2026-12-24')
        self.assertEqual(cfg['gate']['min_trades'], 50)
        self.assertEqual(cfg['gate']['min_success_rate_net_2'], 0.64)
        self.assertFalse(cfg['orders_enabled'])
        self.assertEqual(cfg['status'], 'NOT_READY')
        self.assertEqual(cfg['historical_test']['trades'], 199)
        self.assertEqual(cfg['historical_test']['successes'], 77)
        self.assertEqual(cfg['wallet_usd'], 487)

    def test_summary_empty(self):
        s = live1_manual.summarize([], [])
        self.assertEqual(s['signals'], 0)
        self.assertEqual(s['matured'], 0)
        self.assertFalse(s['gate_judged'])
        self.assertFalse(s['gate_pass'])
        self.assertEqual(s['status'], 'NOT_READY')

    def test_alert_format(self):
        sig = {'side': 1, 'spot': 7426.28, 'day_high': 7436.59,
               'day_low': 7393.87, 'mom10': 3.3, 'strike': 7430,
               'target': 7442.0, 'stop': 7418.0, 'invalidation': 7422.0}
        text = live1_manual.alert_format(sig, spot_age_seconds=9)
        self.assertIn('7430', text)
        self.assertIn('487', text)
        self.assertIn('سلسلة العقود', text)


if __name__ == '__main__':
    unittest.main()
