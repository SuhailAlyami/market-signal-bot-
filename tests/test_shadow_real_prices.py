import importlib.util
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

MODULE_PATH = Path(__file__).parents[1] / "research" / "shadow" / "real_prices.py"
spec = importlib.util.spec_from_file_location("shadow_real_prices", MODULE_PATH)
real_prices = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = real_prices
spec.loader.exec_module(real_prices)


class RealPricesTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 18, 15, 0, tzinfo=timezone.utc)
        self.quote = {
            "source": "synthetic-test", "feed_type": "live", "symbol": "SPXW",
            "expiry": "2026-12-18", "strike": 7200, "right": "C",
            "bid": 2.0, "ask": 2.1, "bid_size": 10, "ask_size": 12,
            "quote_timestamp": "2026-12-18T14:59:55Z",
        }

    def test_fresh_live_quote_and_ask_bid_measurement(self):
        entry = real_prices.validate_quote(self.quote, self.now)
        exit_quote = real_prices.validate_quote(
            {**self.quote, "bid": 2.5, "ask": 2.6,
             "quote_timestamp": "2026-12-18T15:29:55Z"},
            self.now + timedelta(minutes=30),
        )
        self.assertTrue(entry["eligible_forward"])
        result = real_prices.shadow_option_result(
            entry, exit_quote, fees_per_contract_round_trip=1.3)
        self.assertEqual(result["status"], "measured")
        self.assertAlmostEqual(result["pnl_usd"], 38.7)

    def test_stale_wide_and_indicative_are_censored(self):
        stale = real_prices.validate_quote(
            {**self.quote, "quote_timestamp": "2026-12-18T14:59:00Z"}, self.now)
        wide = real_prices.validate_quote(
            {**self.quote, "bid": 1.0, "ask": 2.0}, self.now)
        indicative = real_prices.validate_quote(
            {**self.quote, "feed_type": "indicative"}, self.now)
        self.assertIn("stale_quote", stale["censor_reasons"])
        self.assertIn("spread_too_wide_points", wide["censor_reasons"])
        self.assertIn("feed_not_live_entitled", indicative["censor_reasons"])
        self.assertFalse(stale["eligible_forward"])
        self.assertFalse(wide["eligible_forward"])
        self.assertFalse(indicative["eligible_forward"])


if __name__ == "__main__":
    unittest.main()
