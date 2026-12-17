import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'range_alert'))

import expvix_live as X
import or30_sweep as O
import render_breakout as R
from detector_metrics import summarize
from partial_bars import QuoteBarBuilder
from poll_schedule import aligned_poll_delay, parse_poll_seconds, seconds_until_boundary
from hunter_session import run_loop
from render_breakout import State
from tests.test_render_breakout import day_bars
from tests.test_expvix_live import day as expvix_day


class YahooFailClosedTests(unittest.TestCase):
    def test_breakout_rejects_bar_older_than_two_minutes(self):
        bars = day_bars()
        entry_end = bars[40][0] + timedelta(minutes=5)
        sent = []
        with tempfile.TemporaryDirectory() as d:
            state = State(os.path.join(d, 's.json'))
            self.assertEqual(R.check(entry_end + timedelta(minutes=3), state,
                                     lambda text: sent.append(text) or True,
                                     fetch=lambda now: bars), 0)
            self.assertEqual(R.check(entry_end + timedelta(seconds=30), state,
                                     lambda text: sent.append(text) or True,
                                     fetch=lambda now: bars), 1)
        self.assertIn('Yahoo SPY 5m (delayed/unverified)', sent[0])
        self.assertIn('عمر الشمعة عند الرصد: 30 ثانية', sent[0])
        self.assertIn('ليس أمر دخول', sent[0])

    def test_expvix_rejects_three_minute_old_bar(self):
        spx, vix = expvix_day(19.5)
        fetch = lambda sym, now: spx if sym == '^GSPC' else vix
        sent = []
        with tempfile.TemporaryDirectory() as d:
            state = State(os.path.join(d, 's.json'))
            bar_end = spx[640][0] + timedelta(minutes=5)
            self.assertEqual(X.check(bar_end + timedelta(minutes=3), state,
                                     lambda text: sent.append(text) or True, fetch), 0)
            self.assertEqual(X.check(bar_end + timedelta(seconds=30), state,
                                     lambda text: sent.append(text) or True, fetch), 1)
        self.assertIn('delayed/unverified', sent[0])
        self.assertIn('عمر الشمعة 30 ثانية', sent[0])

    def test_or30_message_labels_delayed_source_and_age(self):
        start = datetime(2026, 11, 24, 15, 0, tzinfo=timezone.utc)
        signal = dict(t=start, d=1, e=7000, stop=6990, tgt=7020, hi=6995, lo=6980)
        text = O.message(signal, start + timedelta(minutes=5, seconds=45))
        self.assertIn('Yahoo ^GSPC 5m (delayed/unverified)', text)
        self.assertIn('45 ثانية', text)
        self.assertEqual(O.MAX_SIGNAL_AGE, timedelta(minutes=2))


class PollScheduleTests(unittest.TestCase):
    def test_boundary_alignment(self):
        now = datetime(2026, 12, 17, 15, 0, 45, tzinfo=timezone.utc)
        self.assertEqual(seconds_until_boundary(now, 60), 17)
        self.assertEqual(seconds_until_boundary(now.replace(second=2), 60), 60)
        self.assertEqual(seconds_until_boundary(now.replace(second=20), 30), 12)

    def test_overrun_has_minimum_gap(self):
        now = datetime(2026, 12, 17, 15, 1, 1, tzinfo=timezone.utc)
        self.assertEqual(aligned_poll_delay(now, 60, elapsed=90), 5)

    def test_parse_poll_seconds_is_bounded_and_safe(self):
        with mock.patch.dict(os.environ, {'X_POLL': '15'}):
            self.assertEqual(parse_poll_seconds('X_POLL', minimum=60), 60)
        with mock.patch.dict(os.environ, {'X_POLL': 'bad'}):
            self.assertEqual(parse_poll_seconds('X_POLL', minimum=60), 60)
        with mock.patch.dict(os.environ, {'X_POLL': '99999'}):
            self.assertEqual(parse_poll_seconds('X_POLL', minimum=60), 3600)

    def test_hunter_session_aligns_to_minute_boundary(self):
        wall = [datetime(2026, 12, 17, 15, 0, 45, tzinfo=timezone.utc)]
        mono = [0.0]
        starts = []
        def tick():
            starts.append(wall[0].second)
            wall[0] += timedelta(seconds=17)
            mono[0] += 17
            return {'status': 'OBSERVED' if len(starts) < 3 else 'NY_CLOSED'}
        def sleep(n):
            wall[0] += timedelta(seconds=n)
            mono[0] += n
        run_loop('.', tick=tick, clock=lambda: wall[0], monotonic=lambda: mono[0],
                 sleep=sleep, max_hours=1)
        self.assertEqual(starts, [45, 2, 2])

    def test_dst_transition_keeps_epoch_boundary_alignment(self):
        ny = ZoneInfo('America/New_York')
        before = datetime(2026, 3, 8, 1, 59, 45, tzinfo=ny)
        after = before.astimezone(timezone.utc) + timedelta(seconds=17)
        self.assertEqual(after.astimezone(ny).hour, 3)  # spring-forward gap
        self.assertEqual(seconds_until_boundary(before, 60), 17)


class PartialBarTests(unittest.TestCase):
    def test_provisional_bar_has_no_volume_or_notify_eligibility(self):
        builder = QuoteBarBuilder(30)
        start = datetime(2026, 12, 17, 15, 0, 1, tzinfo=timezone.utc)
        builder.add(100, start, start, realtime_verified=True)
        snap = builder.add(101, start + timedelta(seconds=5), start + timedelta(seconds=5),
                           realtime_verified=True)
        self.assertEqual((snap['open'], snap['high'], snap['close'], snap['sample_count']), (100, 101, 101, 2))
        self.assertIsNone(snap['volume'])
        self.assertTrue(snap['partial'])
        self.assertTrue(snap['provisional'])
        self.assertFalse(snap['notify_eligible'])

    def test_gap_and_out_of_order_samples_fail_closed(self):
        builder = QuoteBarBuilder(15, max_gap_seconds=5)
        start = datetime(2026, 12, 17, 15, 0, 1, tzinfo=timezone.utc)
        self.assertIsNotNone(builder.add(100, start, start))
        self.assertIsNone(builder.add(101, start, start))
        snap = builder.add(102, start + timedelta(seconds=20), start + timedelta(seconds=20))
        self.assertTrue(snap['gap_before'])
        self.assertEqual(snap['sample_count'], 1)
        self.assertEqual(builder.rejected['stale_or_out_of_order'], 1)
        self.assertEqual(builder.rejected['gap'], 1)


class DetectorMetricsTests(unittest.TestCase):
    def test_summary_counts_false_trigger_proxy_and_delay(self):
        records = [
            {'record_type': 'event', 'event_id': 'a', 'state': 'SETUP', 'detection_delay_seconds': 10},
            {'record_type': 'event', 'event_id': 'b', 'state': 'TRIGGER', 'detection_delay_seconds': 20},
            {'record_type': 'event', 'event_id': 'c', 'state': 'TRIGGER', 'detection_delay_seconds': 30},
            {'record_type': 'heartbeat', 'timestamp': '2026-12-18T15:00:00+00:00'},
            {'record_type': 'outcome', 'event_id': 'b', 'status': 'observed',
             'underlying_return_bps': 5, 'underlying_points': 3.0,
             'favorable_excursion_bps': 8, 'adverse_excursion_bps': -2},
            {'record_type': 'outcome', 'event_id': 'c', 'status': 'observed',
             'underlying_return_bps': -1, 'underlying_points': -0.5,
             'favorable_excursion_bps': 3, 'adverse_excursion_bps': -6},
            {'record_type': 'outcome', 'event_id': 'x', 'status': 'unobservable_gap'},
        ]
        result = summarize(records)
        self.assertIsNone(result['setup_to_trigger_rate'])
        self.assertEqual(result['false_trigger_proxy_rate'], 0.5)
        self.assertEqual(result['censored_outcomes'], 1)
        self.assertEqual(result['mean_trigger_points_5m_net_cost_1'], 0.25)
        self.assertEqual(result['net_win_rate_after_cost'], 0.5)
        self.assertEqual(result['false_triggers_per_observed_session'], 1.0)
        self.assertIsNotNone(result['false_trigger_proxy_wilson95'])
        self.assertEqual(result['median_detection_delay_seconds'], 20)
        self.assertIsNone(result['lead_time_vs_movement_onset'])


if __name__ == '__main__':
    unittest.main()


class PollScheduleValidationTests(unittest.TestCase):
    def test_nonfinite_poll_inputs_fail_closed(self):
        import poll_schedule
        with self.assertRaises(ValueError):
            poll_schedule.seconds_until_boundary(0, interval=float('nan'))
        with self.assertRaises(ValueError):
            poll_schedule.start_to_start_delay(60, float('inf'))
        with self.assertRaises(ValueError):
            poll_schedule.parse_poll_seconds('X', minimum=120, maximum=60)
