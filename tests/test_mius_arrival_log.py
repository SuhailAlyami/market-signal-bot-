import json
import os
import tempfile
import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

from mius_arrival_log import build_record, collect_once, session_of, summarize

NY = ZoneInfo("America/New_York")
# 2026-12-22 is a Tuesday; 10:00 NY is inside the regular session.
REGULAR = datetime(2026, 12, 22, 10, 0, tzinfo=NY).timestamp()
PREMARKET = datetime(2026, 12, 22, 8, 0, tzinfo=NY).timestamp()
WEEKEND = datetime(2026, 12, 26, 10, 0, tzinfo=NY).timestamp()


def fresh_spot():
    return {"status": "FRESH_UNVERIFIED", "usable": True, "price": 7340.5,
            "market_time": REGULAR - 1, "received_at": REGULAR,
            "age_seconds": 1.0, "live_verified": False,
            "suitable_for_order": False}


class RecordTests(unittest.TestCase):
    def test_fresh_is_research_only_never_live_verified(self):
        r = build_record(fresh_spot())
        self.assertEqual(r["quality_status"], "RESEARCH_ONLY")
        self.assertEqual(r["instrument"], "SPX_CASH")
        self.assertEqual(r["age_ms"], 1000)
        self.assertEqual(r["session"], "regular")
        self.assertFalse(r["live_verified"])
        self.assertTrue(r["event_timestamp"] < r["receipt_timestamp"])

    def test_stale_and_429_fail_closed_as_invalid(self):
        stale = {**fresh_spot(), "status": "STALE_REJECTED", "usable": False,
                 "market_time": REGULAR - 600}
        r = build_record(stale)
        self.assertEqual(r["quality_status"], "INVALID")
        self.assertFalse(r["usable"])
        limited = {"status": "PROVIDER_ERROR", "http_status": 429,
                   "usable": False, "live_verified": False,
                   "suitable_for_order": False}
        r = build_record(limited, receipt_epoch=REGULAR)
        self.assertEqual(r["quality_status"], "INVALID")
        self.assertEqual(r["http_status"], 429)
        self.assertIsNone(r["event_timestamp"])

    def test_session_labels(self):
        self.assertEqual(session_of(REGULAR), "regular")
        self.assertEqual(session_of(PREMARKET), "premarket")
        self.assertEqual(session_of(WEEKEND), "closed")


class CollectTests(unittest.TestCase):
    def test_no_request_outside_regular_session(self):
        calls = []
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "log.jsonl")
            record, fetched = collect_once(
                out, fetch_fn=lambda: calls.append(1) or fresh_spot(),
                now_fn=lambda: PREMARKET)
            self.assertFalse(fetched)
            self.assertTrue(record["skipped"])
            self.assertEqual(calls, [])
            self.assertFalse(os.path.exists(out))

    def test_one_request_and_append_inside_session(self):
        calls = []
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "log.jsonl")
            record, fetched = collect_once(
                out, fetch_fn=lambda: calls.append(1) or fresh_spot(),
                now_fn=lambda: REGULAR)
            self.assertTrue(fetched)
            self.assertEqual(len(calls), 1)
            with open(out, encoding="utf-8") as fh:
                lines = fh.read().strip().splitlines()
            self.assertEqual(json.loads(lines[0])["quality_status"],
                             "RESEARCH_ONLY")


class SummarizeTests(unittest.TestCase):
    def test_summary_counts_ages_gaps_and_429(self):
        records = [build_record(fresh_spot()),
                   build_record({"status": "PROVIDER_ERROR", "http_status": 429,
                                 "usable": False}, receipt_epoch=REGULAR + 300)]
        s = summarize(records)
        self.assertEqual(s["records"], 2)
        self.assertEqual(s["usable"], 1)
        self.assertEqual(s["http_429"], 1)
        self.assertEqual(s["age_ms_median"], 1000)
        self.assertEqual(s["max_receipt_gap_seconds"], 300.0)
        self.assertEqual(s["regular_session_count"], 1)


if __name__ == "__main__":
    unittest.main()
