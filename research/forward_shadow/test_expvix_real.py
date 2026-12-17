import os, sys, unittest
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import expvix_real as X

T0 = datetime(2026, 12, 18, 15, 0, tzinfo=timezone.utc)  # 10:00 NY


def signal(minutes=0, direction=1):
    return dict(event_id=f's{minutes}', detected_at=(T0+timedelta(minutes=minutes)).isoformat(),
                direction=direction)


def quote(at, bid=2.0, ask=2.2, **kw):
    q = dict(symbol='SPXW', expiry='2026-12-18', right='C', strike=7000,
             bid=bid, ask=ask, quote_time=at.isoformat(), live_verified=True,
             contract_id=123, source='IBKR Gateway TWS API', market_data_type=1,
             bid_size=5, ask_size=7, size_status='provided')
    q.update(kw)
    return q


class ExpvixRealTests(unittest.TestCase):
    def test_first_per_30_minutes_and_max_three_per_day(self):
        picked = X.select_signals([signal(m) for m in (0, 5, 29, 30, 61, 92, 123)])
        self.assertEqual([p['event_id'] for p in picked], ['s0', 's30', 's61'])

    def test_real_quote_net_and_mandatory_stress(self):
        result = X.score_trade(signal(), quote(T0), quote(T0+timedelta(minutes=30), bid=3.5, ask=3.7),
                               fees_points=0.1)
        self.assertEqual(result['status'], 'scored')
        self.assertAlmostEqual(result['net_points'], 1.2)
        self.assertAlmostEqual(result['stressed_net_points'], 0.2)

    def test_stale_crossed_wide_or_model_quote_is_censored(self):
        for entry in (quote(T0-timedelta(seconds=11)),
                      quote(T0, bid=2.3, ask=2.2),
                      quote(T0, bid=2.0, ask=3.0),
                      quote(T0, live_verified=False),
                      quote(T0, strike=7002), quote(T0, contract_id=None), quote(T0, size_status='not_provided')):
            with self.subTest(entry=entry):
                result = X.score_trade(signal(), entry, quote(T0+timedelta(minutes=30)))
                self.assertEqual(result['status'], 'censored')

    def test_event_precision_recall_lead_and_false_alarms(self):
        signals = [signal(0), signal(40), signal(80, direction=-1)]
        events = [dict(event_id='e1', direction=1, onset_at=(T0+timedelta(minutes=5)).isoformat()),
                  dict(event_id='e2', direction=-1, onset_at=(T0+timedelta(minutes=75)).isoformat())]
        result = X.event_metrics(signals, events, sessions_observed=2)
        self.assertEqual(result['precision'], 2/3)
        self.assertEqual(result['recall'], 1.0)
        self.assertEqual(result['false_alarms_per_session'], 0.5)
        self.assertEqual(result['median_lead_minutes'], 0.0)

    def test_promotion_is_count_only_before_frozen_sample(self):
        trades = [dict(status='scored', day='2026-12-18', stressed_net_points=5.0)] * 149
        self.assertTrue(X.promotion_verdict(trades)['verdict'].startswith('COLLECTING'))


if __name__ == '__main__':
    unittest.main()
