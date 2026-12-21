import os
import sys
import unittest
from datetime import date, datetime, timedelta, timezone
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import first_hour as F
from daily_range import NY, DataUnavailable


def at(h, mi, day=(2026, 11, 24)):
    return datetime(*day, h, mi, tzinfo=NY).astimezone(timezone.utc)


class FirstHourTests(unittest.TestCase):
    def test_levels_and_tiers(self):
        lv = F.levels(7010, 6990, 7000, 100)
        self.assertAlmostEqual(lv['up'][0], 7010+28.9)
        self.assertAlmostEqual(lv['dn'][1], 6990-73.6)
        self.assertEqual(lv['big_tier'], 0)                      # range 0.2 m: small first hour
        self.assertEqual(F.levels(7030, 6990, 7000, 100)['big_tier'], 1)
        self.assertEqual(F.levels(7050, 6990, 7000, 100)['big_tier'], 2)

    def test_message_has_levels_odds_and_source(self):
        lv = F.levels(7050, 6990, 7020, 100)
        text = F.message(at(10, 30).astimezone(NY).date(), lv, at(10, 30).astimezone(NY))
        for s in ('7,050', '6,990', '7,079', '75%', '95%', 'مرتفع', '29%', 'Yahoo', '10:30',
                  'تبقى ≤', 'يبقى ≥', 'قد تُكسر القمة والقاع معًا', 'تاريخيًا'):
            self.assertIn(s, text)
        self.assertNotIn('الحد المرجّح', text); self.assertNotIn('الأقصى', text)

    def test_window_and_holiday(self):
        with mock.patch.object(F.CAL, 'is_session', return_value=False):
            self.assertIsNone(F.build(now=at(10, 45)))
        with mock.patch.object(F.CAL, 'is_session', return_value=True):
            self.assertEqual(F.build(now=at(9, 50)), 'EARLY')
            self.assertEqual(F.build(now=at(13, 0)), 'LATE')

    def test_build_uses_complete_first_hour(self):
        t0 = at(9, 30).astimezone(NY)
        bars = [(t0+timedelta(minutes=5*i), 7000+i, 6990-i, 6995+i) for i in range(12)]
        with mock.patch.object(F.CAL, 'is_session', return_value=True), \
             mock.patch.object(F, 'first_hour_bars', return_value=bars), \
             mock.patch.object(F, 'last_close', side_effect=[(date(2026,11,23), 7000.0), (date(2026,11,23), 16.0)]):
            text = F.build(now=at(10, 40))
        self.assertIn('7,011', text)          # first-hour high
        self.assertIn('6,979', text)          # first-hour low
        self.assertIn('10:30 نيويورك', text)

    def test_incomplete_hour_fails_closed(self):
        r = {'timestamp': [int(at(9, 30).timestamp())], 'indicators': {'quote': [{'high': [1], 'low': [1], 'close': [1]}]}}
        with mock.patch.object(F, 'yahoo_chart', return_value=r):
            with self.assertRaises(DataUnavailable):
                F.first_hour_bars(at(9, 30).astimezone(NY).date())

    def test_score_and_live_record(self):
        import json, tempfile
        fh = F.levels(7010, 6990, 7000, 100)
        s = F.score(fh, 7030, 6960, 7060)
        self.assertEqual((s['up70'], s['up90'], s['dn70'], s['dn90'], s['big']), (True, True, False, True, True))
        with tempfile.TemporaryDirectory() as d:
            spx = {}
            for i in range(25):
                day = f'2026-12-{i+1:02d}'
                open(f'{d}/{day}.json', 'w').write(json.dumps({'session': day, **fh}))
                spx[day] = (7000, 7100, 6980, 7000)        # high beyond the 90% level every day
            lines = F.record_lines(d, spx, '2026-12-25')
        self.assertIn('❌', lines[0])
        self.assertIn('0/25', lines[1])
        self.assertIn('⚠️', lines[1])                       # promised 75%, live 0/25: flagged automatically
        self.assertEqual(F.record_lines(None, {}, '2026-12-25'), [])


class Vix1dTests(unittest.TestCase):
    def test_tiers(self):
        self.assertEqual(F.vix1d_line(None), [])
        self.assertIn('هادئ', F.vix1d_line(8.0)[0])
        self.assertIn('متوسط', F.vix1d_line(10.0)[0])
        hi = F.vix1d_line(20.0)[0]
        self.assertIn('مرتفع', hi); self.assertIn('تاريخيًا (2026)', hi); self.assertIn('62%', hi); self.assertIn('34%', hi)

    def test_vix1d_now_rejects_stale_previous_session_and_failures(self):
        from datetime import datetime, timezone
        def chart(ts_vals):
            return lambda sym, q: {'timestamp': [int(t.timestamp()) for t, _ in ts_vals],
                                   'indicators': {'quote': [{'close': [v for _, v in ts_vals]}]}}
        now = datetime(2026, 12, 1, 15, 40, tzinfo=timezone.utc)                      # 10:40 NY
        fresh = [(datetime(2026, 12, 1, 15, 25, tzinfo=timezone.utc), 13.5)]
        self.assertEqual(F.vix1d_now(now, chart=chart(fresh)), 13.5)
        self.assertEqual(F.vix1d_now(now.replace(tzinfo=None), chart=chart(fresh)), 13.5)   # naive = UTC
        yday = [(datetime(2026, 11, 30, 20, 55, tzinfo=timezone.utc), 39.0)]        # previous session's close spike
        self.assertIsNone(F.vix1d_now(now, chart=chart(yday)))
        old = [(datetime(2026, 12, 1, 14, 35, tzinfo=timezone.utc), 12.0)]          # same day but 65 min old
        self.assertIsNone(F.vix1d_now(now, chart=chart(old)))
        future = [(datetime(2026, 12, 1, 16, 30, tzinfo=timezone.utc), 50.0)]       # after `now`: ignored (replays)
        self.assertIsNone(F.vix1d_now(now, chart=chart(future)))
        self.assertIsNone(F.vix1d_now(now, chart=chart([])))
        def boom(sym, q): raise OSError('down')
        self.assertIsNone(F.vix1d_now(now, chart=boom))



if __name__ == '__main__':
    unittest.main()
