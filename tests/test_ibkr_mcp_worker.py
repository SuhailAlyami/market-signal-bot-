from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

import ibkr_mcp_worker as worker


class WorkerTests(unittest.TestCase):
    def test_reader_starts_by_default_without_implicit_authorization(self):
        with patch.dict(os.environ, {}, clear=True):
            with patch.object(worker, '_THREAD', None), patch('threading.Thread') as thread:
                self.assertIsNotNone(worker.start_worker())
                thread.return_value.start.assert_called_once()

    def test_network_duration_does_not_add_an_extra_poll_interval(self):
        self.assertEqual(worker.poll_delay(60, 25), 35)
        self.assertEqual(worker.poll_delay(60, 90), 5)  # overrun gap, no catch-up burst

    def test_disabled_worker_never_starts(self):
        with patch.dict(os.environ, {"IBKR_MCP_ENABLED": "false"}):
            with patch("threading.Thread") as thread:
                self.assertIsNone(worker.start_worker())
                thread.assert_not_called()
            self.assertEqual(worker.get_status()["status"], "disabled")

    def test_authorization_required_saved_without_enabling_orders(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "snapshot.json"
            report = {"status": "authorization_required", "readiness": "NOT_READY", "orders_enabled": False,
                      "observed_at": datetime.now(timezone.utc).isoformat(), "reason": "authorize_runtime_separately"}
            with patch.dict(os.environ, {"IBKR_MCP_ENABLED": "true", "IBKR_MCP_REPORT": str(path)}):
                with patch("ibkr_mcp_client.run_collection", new=AsyncMock(return_value=report)) as collect:
                    self.assertEqual(worker.poll_once(), report)
                    collect.assert_awaited_once()
                    self.assertFalse(collect.await_args.kwargs['authorize'])
                    self.assertTrue(callable(collect.await_args.kwargs['history_sink']))
                self.assertEqual(worker.get_status()["status"], "authorization_required")
                self.assertEqual(json.loads(path.read_text()), report)

    def test_exception_becomes_redacted_error_report(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "snapshot.json"
            with patch.dict(os.environ, {"IBKR_MCP_REPORT": str(path)}):
                with patch("ibkr_mcp_client.run_collection", new=AsyncMock(side_effect=RuntimeError("private token"))):
                    report = worker.poll_once()
            self.assertEqual(report["status"], "error")
            self.assertFalse(report["orders_enabled"])
            self.assertNotIn("private token", path.read_text())

    def test_existing_worker_not_duplicated(self):
        with patch.dict(os.environ, {"IBKR_MCP_ENABLED": "true"}):
            with patch.object(worker, "_THREAD") as thread:
                thread.is_alive.return_value = True
                self.assertIs(worker.start_worker(), thread)
