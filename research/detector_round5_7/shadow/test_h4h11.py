import unittest
import h4h9, h4h11

class TestH4H11(unittest.TestCase):
    def test_single_change_spacing(self):
        self.assertEqual(h4h11.SPACING_MINUTES, 60)
        self.assertEqual(h4h11.COUNT_FROM_SESSION_AFTER, '2026-12-18')
        cfg = h4h11.load_config()
        base = h4h9.load_config()
        self.assertEqual(cfg['threshold'], base['threshold'])
        self.assertEqual(cfg['features'], base['features'])
        self.assertEqual(cfg['exit'], base['exit'])
        self.assertEqual(cfg['decision_window_ny'], base['decision_window_ny'])
        self.assertEqual(cfg['spacing_minutes'], 60)
        self.assertFalse(cfg['orders_enabled'])

    def test_summary_empty(self):
        s = h4h11.summarize([], [])
        self.assertEqual(s['signals'], 0)
        self.assertEqual(s['status'], 'NOT_READY')
        self.assertFalse(s['gate_pass'])

if __name__ == '__main__':
    unittest.main()
