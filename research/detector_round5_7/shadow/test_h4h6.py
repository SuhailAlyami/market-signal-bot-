import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import h4h6  # noqa: E402


def spx_bars(closes):
    idx = pd.date_range('2026-12-21 15:00', periods=len(closes),
                        freq='5min', tz='UTC')  # 10:00 NY
    return pd.DataFrame({'open': closes, 'high': closes, 'low': closes,
                         'close': closes, 'volume': [1] * len(closes)},
                        index=idx)


class H4H6Test(unittest.TestCase):
    def test_frozen_config(self):
        cfg = h4h6.load_config()
        self.assertEqual(cfg['candidate'],
                         'H4_microstructure+H6_adaptive_exit')
        self.assertEqual(cfg['train_through'], '2026-12-17')
        self.assertEqual(cfg['train_sessions'], 49)
        self.assertEqual(cfg['threshold_quantile'], 0.90)
        self.assertEqual(len(cfg['features']), 41)
        self.assertEqual(cfg['features'][-10:], h4h6.MICRO)
        self.assertEqual(cfg['gate'], {'min_signals': 100,
                                       'min_sessions': 40})
        self.assertFalse(cfg['orders_enabled'])

    def test_score_row_and_nan_guard(self):
        cfg = h4h6.load_config()
        row = pd.Series({c: 0.0 for c in cfg['features']})
        scored = h4h6.score_row(row, cfg)
        self.assertIsNotNone(scored)
        self.assertTrue(0.0 <= scored['p_timing30'] <= 1.0)
        self.assertIn(scored['side'], (1, -1))
        row[cfg['features'][0]] = np.nan
        self.assertIsNone(h4h6.score_row(row, cfg))

    def test_adaptive_exit_shared_with_h6(self):
        bars = spx_bars([1000, 1000, 1001, 1002.5, 1002, 1001, 1000,
                         999, 998])
        out = h4h6.adaptive_outcome(bars, bars.index[0], 1)
        self.assertEqual(out['exit_reason'], 'take_0.18pct')
        self.assertAlmostEqual(out['net_2'], 0.5)

    def test_gate_cannot_pass_below_minimums(self):
        signals = [{'session_date': '2026-12-21'}]
        outcomes = [{'session_date': '2026-12-21', 'gross_points': 5.0,
                     'true_detection': True, 'direction_correct': True,
                     'event_lead_minutes': 10}]
        s = h4h6.summarize(signals, outcomes)
        self.assertEqual(s['candidate'],
                         'H4_microstructure+H6_adaptive_exit')
        self.assertFalse(s['gate_pass'])
        self.assertEqual(s['status'], 'NOT_READY')

    def test_collector_records_nothing_on_training_sessions(self):
        review = Path(__file__).resolve().parent.parent
        sys.path.insert(0, str(review / 'detection_fix'))
        import run_detection_fix as base
        import collect_shadow as cs
        bars = {s: base.load(s) for s in base.SYMBOLS}
        received = bars['^GSPC'].index.max() + pd.Timedelta(seconds=60)
        signal, summary = cs.run_h4h6(bars, received)
        self.assertIsNone(signal)
        self.assertEqual(summary['signals'], 0)
        self.assertEqual(summary['status'], 'NOT_READY')
        self.assertFalse(summary['orders_enabled'])


if __name__ == '__main__':
    unittest.main()
