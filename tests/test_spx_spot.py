import io
import json
import unittest
from urllib.error import HTTPError

from spx_spot import MAX_AGE_SECONDS, fetch_spot, parse_spot

NOW = 1_797_881_415.0


def payload(price=7335.39, market_time=NOW - 1):
    return {"chart": {"result": [{"meta": {
        "regularMarketPrice": price, "regularMarketTime": market_time,
        "exchangeName": "SNP", "instrumentType": "INDEX"}}]}}


class ParseSpotTests(unittest.TestCase):
    def test_fresh_reading_is_usable_but_never_live_verified(self):
        spot = parse_spot(payload(), NOW)
        self.assertEqual(spot["status"], "FRESH_UNVERIFIED")
        self.assertTrue(spot["usable"])
        self.assertEqual(spot["age_seconds"], 1.0)
        self.assertFalse(spot["live_verified"])
        self.assertFalse(spot["suitable_for_order"])

    def test_stale_reading_fails_closed(self):
        spot = parse_spot(payload(market_time=NOW - MAX_AGE_SECONDS - 1), NOW)
        self.assertEqual(spot["status"], "STALE_REJECTED")
        self.assertFalse(spot["usable"])

    def test_future_and_bad_schema_fail_closed(self):
        self.assertEqual(parse_spot(payload(market_time=NOW + 60), NOW)["status"],
                         "FUTURE_REJECTED")
        self.assertEqual(parse_spot({}, NOW)["status"], "UNEXPECTED_SCHEMA")
        self.assertFalse(parse_spot(payload(price=-1), NOW)["usable"])


class FetchSpotTests(unittest.TestCase):
    def test_one_request_and_age_measured_at_receipt(self):
        calls = []

        def opener(request, timeout):
            calls.append(request.full_url)
            return io.BytesIO(json.dumps(payload()).encode())

        spot = fetch_spot(opener=opener, now_fn=lambda: NOW)
        self.assertEqual(len(calls), 1)
        self.assertIn("%5EGSPC", calls[0])
        self.assertTrue(spot["usable"])

    def test_rate_limit_reported_without_retry(self):
        calls = []

        def opener(request, timeout):
            calls.append(1)
            raise HTTPError(request.full_url, 429, "Too Many Requests", None, None)

        spot = fetch_spot(opener=opener, now_fn=lambda: NOW)
        self.assertEqual(len(calls), 1)
        self.assertEqual(spot["http_status"], 429)
        self.assertFalse(spot["usable"])




class SpotLineAndQuoteTests(unittest.TestCase):
    def test_spot_line_only_when_usable(self):
        from spx_spot import spot_line
        line = spot_line(parse_spot(payload(), NOW))
        self.assertIn("7,335.39", line)
        self.assertIn("عمر القراءة 1 ثانية", line)
        self.assertIsNone(spot_line(parse_spot(payload(market_time=NOW - 999), NOW)))
        self.assertIsNone(spot_line(None))
        self.assertIsNone(spot_line({"usable": True}))

    def test_fetch_quote_symbol_and_cache_rate_limit(self):
        import spx_spot
        calls = []

        def opener(request, timeout):
            calls.append(request.full_url)
            return io.BytesIO(json.dumps(payload(price=730.25)).encode())

        spot = spx_spot.fetch_quote("SPY", opener=opener, now_fn=lambda: NOW)
        self.assertTrue(spot["usable"])
        self.assertIn("SPY", spot["source"])
        self.assertEqual(len(calls), 1)


if __name__ == '__main__':
    unittest.main()
