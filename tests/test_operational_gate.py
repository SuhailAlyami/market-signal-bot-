import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from operational_gate import DailyNotificationGate, evaluate_readiness

UTC = timezone.utc
NOW = datetime(2026, 12, 18, 15, 0, tzinfo=UTC)


def evidence(**overrides):
    stamp = NOW.isoformat()
    value = {
        name: {"verified": True, "verified_at": stamp}
        for name in (
            "persistent_host", "durable_state", "live_underlying_verified",
            "live_option_book_verified", "quote_timestamps_verified",
            "delivery_dedupe_verified", "exit_delivery_verified",
        )
    }
    value["forward_net_evidence"] = {
        "verified": True, "verified_at": stamp, "net_after_costs": True,
        "sessions": 100, "samples": 150, "net_ci_lower": 0.01,
    }
    value.update(overrides)
    return value


class ReadinessTests(unittest.TestCase):
    def test_missing_evidence_is_shadow_not_ready(self):
        result = evaluate_readiness({}, now=NOW)
        self.assertEqual(result["readiness"], "NOT_READY")
        self.assertFalse(result["executable_alerts_allowed"])
        self.assertTrue(result["shadow_allowed"])
        self.assertIn("forward_net_evidence", result["blockers"])

    def test_complete_fresh_evidence_is_required(self):
        self.assertTrue(evaluate_readiness(evidence(), now=NOW)["executable_alerts_allowed"])
        stale = evidence(persistent_host={
            "verified": True,
            "verified_at": (NOW - timedelta(days=31)).isoformat(),
        })
        self.assertFalse(evaluate_readiness(stale, now=NOW)["executable_alerts_allowed"])

    def test_forward_boolean_or_gross_result_cannot_certify_profit(self):
        for forward in (
            True,
            {"verified": True, "verified_at": NOW.isoformat(),
             "net_after_costs": False, "sessions": 100, "samples": 150,
             "net_ci_lower": 1.0},
            {"verified": True, "verified_at": NOW.isoformat(),
             "net_after_costs": True, "sessions": 100, "samples": 150,
             "net_ci_lower": 0.0},
        ):
            result = evaluate_readiness(evidence(forward_net_evidence=forward), now=NOW)
            self.assertFalse(result["executable_alerts_allowed"])


class DailyGateTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "gate.json"

    def test_shared_cap_dedupe_and_exit_bypass(self):
        gate = DailyNotificationGate(self.path, max_daily=1)
        event = {"event_id": "e1", "scenario_id": "s1", "state": "TRIGGER",
                 "symbol": "SPX", "direction": "UP"}
        self.assertEqual(gate.reserve_event(event, channel="telegram", now=NOW),
                         (True, "reserved"))
        self.assertEqual(gate.reserve_event(event, channel="telegram", now=NOW),
                         (False, "deduplicated"))
        other = {**event, "event_id": "e2", "scenario_id": "s2"}
        self.assertEqual(gate.reserve_event(other, channel="github", now=NOW),
                         (False, "daily_notification_cap"))
        exit_event = {**event, "event_id": "e3", "state": "EXIT"}
        self.assertTrue(gate.reserve_event(exit_event, channel="telegram", now=NOW)[0])
        self.assertFalse(gate.reserve_event(exit_event, channel="telegram", now=NOW)[0])
        # A different channel still needs its own exit copy.
        self.assertTrue(gate.reserve_event(exit_event, channel="github", now=NOW)[0])

    def test_corrupt_state_fails_closed(self):
        self.path.write_text("not json", encoding="utf-8")
        gate = DailyNotificationGate(self.path)
        allowed, reason = gate.reserve(
            key="x", channel="telegram", state="TRIGGER", symbol="ES",
            direction="UP", now=NOW)
        self.assertFalse(allowed)
        self.assertEqual(reason, "notification_state_unreadable")


if __name__ == "__main__":
    unittest.main()


class OperationalHealthTests(unittest.TestCase):
    def test_missing_evidence_report_is_shadow_and_orders_off(self):
        from operational_health import build_report
        report = build_report(now=NOW)
        self.assertEqual(report["readiness"], "NOT_READY")
        self.assertEqual(report["mode"], "SHADOW")
        self.assertFalse(report["executable_alerts_allowed"])
        self.assertFalse(report["orders_enabled"])
