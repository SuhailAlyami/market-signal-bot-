import unittest
import h4h9, h4h10

class TestH4H10(unittest.TestCase):
    def test_single_change_window(self):
        self.assertEqual(h4h10.MIN_MINS, 630)
        cfg = h4h10.load_config()
        base = h4h9.load_config()
        self.assertEqual(cfg['threshold'], base['threshold'])
        self.assertEqual(cfg['features'], base['features'])
        self.assertEqual(cfg['decision_window_ny'], [630, 900])
        self.assertFalse(cfg['orders_enabled'])

    def test_summary_empty(self):
        s = h4h10.summarize([], [])
        self.assertEqual(s['signals'], 0)
        self.assertEqual(s['status'], 'NOT_READY')
        self.assertFalse(s['gate_pass'])

if __name__ == '__main__':
    unittest.main()
