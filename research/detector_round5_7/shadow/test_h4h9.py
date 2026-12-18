import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import h4h6  # noqa: E402
import h4h9  # noqa: E402


class H4H9Test(unittest.TestCase):
    def test_single_change_vs_h4h6(self):
        a, b = h4h6.load_config(), h4h9.load_config()
        self.assertEqual(b['exit']['take_pct'], 0.0024)
        self.assertEqual(b['exit']['stop_pct'], 0.0015)
        for key in ('features', 'threshold', 'timing_model',
                    'direction_model', 'train_through', 'gate'):
            self.assertEqual(a[key], b[key], key)
        self.assertFalse(b['orders_enabled'])

    def test_wider_take_lets_winner_run(self):
        idx = pd.date_range('2026-12-21 15:00', periods=9, freq='5min',
                            tz='UTC')
        closes = [1000, 1000, 1002, 1001, 1000, 998.4, 997, 996, 995]
        bars = pd.DataFrame({'open': closes, 'high': closes,
                             'low': closes, 'close': closes,
                             'volume': [1] * 9}, index=idx)
        # +0.20% close triggers H6 take (0.18%) but not H7 take (0.24%);
        # H7 rides to the -0.12% stop instead.
        self.assertEqual(
            h4h6.adaptive_outcome(bars, bars.index[0], 1)['exit_reason'],
            'take_0.18pct')
        out = h4h9.adaptive_outcome(bars, bars.index[0], 1)
        self.assertEqual(out['exit_reason'], 'stop_0.15pct')
        self.assertTrue(out['true_detection'])  # event barrier unchanged

    def test_collector_records_nothing_on_training_sessions(self):
        review = Path(__file__).resolve().parent.parent
        sys.path.insert(0, str(review / 'detection_fix'))
        import run_detection_fix as base
        import collect_shadow as cs
        bars = {s: base.load(s) for s in base.SYMBOLS}
        received = bars['^GSPC'].index.max() + pd.Timedelta(seconds=60)
        signal, summary = cs.run_h4h9(bars, received)
        self.assertIsNone(signal)
        self.assertEqual(summary['signals'], 0)
        self.assertEqual(summary['candidate'],
                         'H4_microstructure+H9_take_0.24pct_stop_0.15pct')
        self.assertEqual(summary['status'], 'NOT_READY')


if __name__ == '__main__':
    unittest.main()
