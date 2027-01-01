"""Offline tests for the month-end last-10-minutes alert (no network)."""
import sys
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import daily_range as D  # noqa: E402
import month_end_last10 as M  # noqa: E402


def ny(day, hh, mm):
    return datetime(*map(int, day.split('-')), hh, mm, tzinfo=D.NY).astimezone(timezone.utc)


class MonthEndTests(unittest.TestCase):
    def test_month_end_sessions(self):
        self.assertTrue(M.is_month_end(date(2026, 11, 30)))
        self.assertFalse(M.is_month_end(date(2026, 11, 27)))
        self.assertTrue(M.is_month_end(date(2027, 2, 26)))      # Friday; 27-28 are a weekend
        self.assertTrue(M.is_month_end(date(2026, 12, 31)))

    def test_direction_is_against_the_month(self):
        self.assertEqual(M.decide(7580, 7300)[0], 'up')
        self.assertEqual(M.decide(7000, 7300)[0], 'down')

    def test_waits_then_sends_once(self):
        t = [ny('2026-11-30', 14, 7)]
        def sleep(s): t[0] += timedelta(seconds=s)
        sent = []
        n = M.run(now_fn=lambda: t[0], sleep=sleep, send=sent.append,
                  get_open=lambda s: (date(2026, 11, 2), 7580.0), get_price=lambda now: (now, 7300.0))
        self.assertEqual((n, len(sent)), (1, 1))
        x = t[0].astimezone(D.NY)
        self.assertEqual((x.hour, x.minute), (15, 48))
        self.assertIn('صعود', sent[0]); self.assertIn('CALL', sent[0]); self.assertIn('-3.69%', sent[0])
        self.assertIn('7,305 (+5 نقطة): 86%', sent[0]); self.assertIn('7,320 (+20 نقطة): 24%', sent[0])
        self.assertIn('مقاسة تاريخيًا من سعر 15:50', sent[0])   # targets are not from the 15:48 reading

    def test_down_call_has_lower_targets(self):
        t = [ny('2026-11-30', 15, 0)]
        def sleep(s): t[0] += timedelta(seconds=s)
        sent = []
        M.run(now_fn=lambda: t[0], sleep=sleep, send=sent.append,
              get_open=lambda s: (date(2026, 11, 2), 7000.0), get_price=lambda now: (now, 7300.0))
        self.assertIn('هبوط', sent[0]); self.assertIn('PUT', sent[0])
        self.assertIn('7,295 (−5 نقطة): 86%', sent[0]); self.assertIn('7,280 (−20 نقطة): 24%', sent[0])

    def test_early_start_waits_then_relays_without_sending(self):
        t = [ny('2026-11-30', 8, 0)]
        def sleep(s): t[0] += timedelta(seconds=s)
        boom = lambda *a: (_ for _ in ()).throw(AssertionError('must not send yet'))
        relayed = []
        self.assertEqual(M.run(now_fn=lambda: t[0], sleep=sleep, send=boom, get_open=boom, get_price=boom,
                               relay_fn=lambda: relayed.append(1)), 0)
        self.assertEqual(relayed, [1])
        self.assertEqual(t[0].astimezone(D.NY).hour, 13)       # waited 5 h, then handed over

    def test_queued_job_after_the_send_does_not_send_again(self):
        boom = lambda *a: (_ for _ in ()).throw(AssertionError('must not send twice'))
        start = ny('2026-11-30', 15, 48) + timedelta(seconds=35)   # first job finished at ~15:48:31
        self.assertEqual(M.run(now_fn=lambda: start, sleep=boom, send=boom, get_open=boom, get_price=boom), 0)

    def test_no_message_off_month_end_late_or_stale(self):
        boom = lambda *a: (_ for _ in ()).throw(AssertionError('must not fetch or send'))
        self.assertEqual(M.run(now_fn=lambda: ny('2026-11-27', 14, 0), sleep=boom, send=boom, get_open=boom, get_price=boom), 0)
        self.assertEqual(M.run(now_fn=lambda: ny('2026-11-30', 15, 55), sleep=boom, send=boom, get_open=boom, get_price=boom), 0)
        def stale(now): raise D.DataUnavailable('stale')
        self.assertEqual(M.run(now_fn=lambda: ny('2026-11-30', 15, 40), sleep=lambda s: None, send=boom,
                               get_open=lambda s: (date(2026, 11, 2), 7580.0), get_price=stale), 0)



class FastSpotPriceTests(unittest.TestCase):
    def test_live_price_uses_fast_spot_and_fails_closed_on_stale(self):
        import month_end_last10 as M
        from daily_range import DataUnavailable
        now = datetime(2026, 11, 30, 20, 48, 30, tzinfo=timezone.utc)
        fresh = lambda: {"usable": True, "price": 7300.5,
                         "market_time": now.timestamp() - 1, "age_seconds": 1.0,
                         "status": "FRESH_UNVERIFIED"}
        t, price = M.live_price(now, spot_fetcher=fresh)
        self.assertEqual(price, 7300.5)
        self.assertEqual((now - t).total_seconds(), 1)
        stale = lambda: {"usable": False, "status": "STALE_REJECTED", "age_seconds": 912.0}
        with self.assertRaises(DataUnavailable):
            M.live_price(now, spot_fetcher=stale)
        limited = lambda: {"usable": False, "status": "PROVIDER_ERROR", "http_status": 429}
        with self.assertRaises(DataUnavailable):
            M.live_price(now, spot_fetcher=limited)


if __name__ == '__main__':
    unittest.main()
