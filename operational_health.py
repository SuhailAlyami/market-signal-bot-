"""Read-only shadow/readiness report; no network, secrets, alerts, or orders."""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from detector_metrics import summarize
from operational_gate import load_readiness_evidence


def build_report(*, journal=None, evidence=None, now=None, spot_fetcher=None):
    now = now or datetime.now(timezone.utc)
    gate = load_readiness_evidence(evidence, now=now)
    report = {
        "schema_version": 1,
        "generated_at": now.isoformat(),
        "readiness_gate": gate,
        "readiness": gate["readiness"],
        "mode": gate["mode"],
        "executable_alerts_allowed": gate["executable_alerts_allowed"],
        "shadow_allowed": True,
        "orders_enabled": False,
        "detector_metrics": None,
    }
    if spot_fetcher is not None:
        # Freshness-labelled spot check only; it never affects readiness,
        # executable alerts, or orders.
        report["spx_spot"] = spot_fetcher()
    if journal and Path(journal).exists():
        report["detector_metrics"] = summarize(journal)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Shadow readiness report (read-only)")
    parser.add_argument("--journal", default=None, help="optional Hunter shadow JSONL")
    parser.add_argument("--evidence", default=None, help="optional readiness evidence JSON")
    parser.add_argument("--output", default=None)
    parser.add_argument("--spot", action="store_true",
                        help="include one freshness-labelled Yahoo ^GSPC spot check")
    parser.add_argument("--require-ready", action="store_true",
                        help="exit 2 unless every readiness criterion is proven")
    args = parser.parse_args(argv)
    spot_fetcher = None
    if args.spot:
        from spx_spot import fetch_spot
        spot_fetcher = fetch_spot
    report = build_report(journal=args.journal, evidence=args.evidence,
                          spot_fetcher=spot_fetcher)
    text = json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2, sort_keys=True)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 2 if args.require_ready and report["readiness"] != "READY" else 0


if __name__ == "__main__":
    raise SystemExit(main())
