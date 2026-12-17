"""Operational readiness and shared notification reservation.

This module is deliberately conservative: shadow/research observations may be
recorded and, when explicitly labelled, delivered, but *executable* entry
alerts require retained evidence for every criterion below.  A green CI run,
an open socket, or a fresh-looking delayed quote is not evidence of an edge.

The notification ledger is a same-filesystem, cross-process at-most-once
reservation.  It cannot create a shared limit across independent hosts or
ephemeral deployments; callers must report that limitation rather than claim
global dedupe.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
UTC = timezone.utc

READINESS_CRITERIA = (
    "persistent_host",
    "durable_state",
    "live_underlying_verified",
    "live_option_book_verified",
    "quote_timestamps_verified",
    "forward_net_evidence",
    "delivery_dedupe_verified",
    "exit_delivery_verified",
)

# Exit/invalidation messages must never be suppressed by an entry-alert quota:
# the user may already have acted on the corresponding trigger.
EXIT_STATES = frozenset({"EXIT", "INVALIDATION"})


def _aware(value):
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str):
        parsed = datetime.fromisoformat(value)
    else:
        raise ValueError("timestamp_required")
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("timezone_aware_timestamp_required")
    return parsed.astimezone(UTC)


def evaluate_readiness(evidence, *, now=None, max_evidence_age_days=30):
    """Return a JSON-safe readiness decision from retained evidence.

    ``evidence`` maps each criterion to either a boolean or an object with
    ``verified`` and ``verified_at``.  Missing, malformed, future, or stale
    evidence fails closed.  ``forward_net_evidence`` additionally requires
    ``net_after_costs`` true and positive sample/session counts; a bare
    boolean cannot certify profitability.
    """
    now = _aware(now or datetime.now(UTC))
    if not isinstance(evidence, dict):
        evidence = {}
    blockers = []
    criteria = {}
    for name in READINESS_CRITERIA:
        raw = evidence.get(name)
        verified = False
        verified_at = None
        detail = None
        if isinstance(raw, dict):
            verified = raw.get("verified") is True
            verified_at = raw.get("verified_at")
            if name == "forward_net_evidence" and verified:
                sessions = raw.get("sessions")
                samples = raw.get("samples")
                lower = raw.get("net_ci_lower")
                verified = bool(
                    raw.get("net_after_costs") is True
                    and isinstance(sessions, int) and not isinstance(sessions, bool)
                    and sessions >= 10
                    and isinstance(samples, int) and not isinstance(samples, bool)
                    and samples >= 30
                    and isinstance(lower, (int, float))
                    and not isinstance(lower, bool)
                    and math.isfinite(float(lower)) and float(lower) > 0
                )
                detail = {
                    "sessions": sessions if isinstance(sessions, int) else None,
                    "samples": samples if isinstance(samples, int) else None,
                    "net_ci_lower": float(lower) if isinstance(lower, (int, float))
                    and not isinstance(lower, bool) and math.isfinite(float(lower)) else None,
                }
        # A bare boolean has no retained observation time and cannot prove
        # that a host/feed is still in the claimed state.
        if verified and verified_at is None:
            verified = False
        if verified:
            try:
                stamp = _aware(verified_at)
                age_days = (now - stamp).total_seconds() / 86400
                if age_days < 0 or age_days > max_evidence_age_days:
                    verified = False
            except (TypeError, ValueError):
                verified = False
        criteria[name] = {"verified": bool(verified), "verified_at": verified_at}
        if detail is not None:
            criteria[name].update(detail)
        if not verified:
            blockers.append(name)
    ready = not blockers
    return {
        "readiness": "READY" if ready else "NOT_READY",
        "mode": "LIVE_EXECUTABLE" if ready else "SHADOW",
        "executable_alerts_allowed": ready,
        "shadow_allowed": True,
        "orders_enabled": False,
        "blockers": blockers,
        "missing": blockers,
        "criteria": criteria,
        "evaluated_at": now.isoformat(),
    }


def load_readiness_evidence(path=None, *, now=None):
    """Load an operator-retained evidence JSON file; absence means shadow."""
    selected = path or os.getenv("HUNTER_READINESS_EVIDENCE")
    if not selected:
        return evaluate_readiness({}, now=now)
    try:
        evidence = json.loads(Path(selected).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        result = evaluate_readiness({}, now=now)
        result["evidence_error"] = "readiness_evidence_unreadable"
        return result
    return evaluate_readiness(evidence, now=now)


@contextmanager
def _file_lock(path):
    """Best-effort same-host lock; the ledger itself remains fail-closed."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = (path.with_suffix(path.suffix + ".lock")).open("a+b")
    try:
        if os.name == "nt":
            import msvcrt

            if stream.seek(0, 2) == 0:
                stream.write(b"0")
                stream.flush()
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl

            fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
        yield
    finally:
        try:
            if os.name == "nt":
                import msvcrt

                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        stream.close()


class DailyNotificationGate:
    """Shared daily cap/cooldown/dedupe for outbound research alerts.

    Reservation is durable before any network send.  If delivery then fails
    or its outcome is uncertain, the reservation is retained: at-most-once is
    safer than a duplicate entry alert.  EXIT/INVALIDATION bypass the entry
    cap and cooldown but remain deduplicated per channel and scenario.
    """

    def __init__(self, path, *, max_daily=6, cooldown_seconds=0):
        self.path = Path(path)
        self.max_daily = max(0, int(max_daily))
        self.cooldown_seconds = max(0, int(cooldown_seconds))

    @classmethod
    def from_env(cls, directory=None):
        configured = os.getenv("HUNTER_NOTIFICATION_STATE")
        if configured:
            path = Path(configured)
        else:
            base = Path(directory or os.getenv("HUNTER_STATE_DIR", ".hunter-state"))
            path = base / "notification-gate.json"
        try:
            max_daily = int(os.getenv("HUNTER_DAILY_NOTIFICATION_CAP", "6"))
        except ValueError:
            max_daily = 0  # malformed operator config fails closed
        try:
            cooldown = int(os.getenv("HUNTER_NOTIFICATION_COOLDOWN_SECONDS", "0"))
        except ValueError:
            cooldown = 86400
        return cls(path, max_daily=max_daily, cooldown_seconds=cooldown)

    def _load(self):
        if not self.path.exists():
            return {"version": 1, "day": None, "count": 0, "seen": [], "last": {}}
        data = json.loads(self.path.read_text(encoding="utf-8"))
        if (
            not isinstance(data, dict)
            or data.get("version") != 1
            or not isinstance(data.get("seen"), list)
            or not isinstance(data.get("last"), dict)
            or not isinstance(data.get("count"), int)
            or isinstance(data.get("count"), bool)
            or data.get("count", -1) < 0
        ):
            raise ValueError("invalid_notification_state")
        return data

    def _save(self, data):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + f".tmp-{os.getpid()}")
        with temporary.open("w", encoding="utf-8") as handle:
            json.dump(data, handle, allow_nan=False, ensure_ascii=False, sort_keys=True)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, self.path)

    def reserve(self, *, key, channel, state, symbol, direction, now=None):
        """Reserve one outbound message; return ``(allowed, reason)``."""
        now = _aware(now or datetime.now(UTC))
        key = str(key or "").strip()
        channel = str(channel or "").strip()
        state = str(state or "").strip().upper()
        if not key or not channel or not state:
            return False, "invalid_notification_identity"
        identity = f"{channel}:{state}:{key}"
        try:
            with _file_lock(self.path):
                data = self._load()
                today = now.astimezone(NY).date().isoformat()
                if data.get("day") != today:
                    data.update(day=today, count=0)
                    # Keep recent identities across midnight for exit dedupe;
                    # the daily entry counter is the only daily reset.
                seen = data["seen"]
                if identity in seen:
                    return False, "deduplicated"
                if state not in EXIT_STATES:
                    if data["count"] >= self.max_daily:
                        return False, "daily_notification_cap"
                    group = f"{symbol}:{direction}"
                    last = data["last"].get(group)
                    if last and self.cooldown_seconds:
                        try:
                            elapsed = (now - _aware(last)).total_seconds()
                        except (TypeError, ValueError):
                            return False, "notification_state_unreadable"
                        if elapsed < self.cooldown_seconds:
                            return False, "notification_cooldown"
                    data["count"] += 1
                    data["last"][group] = now.isoformat()
                seen.append(identity)
                data["seen"] = seen[-5000:]
                self._save(data)
                return True, "reserved"
        except (OSError, ValueError, TypeError):
            return False, "notification_state_unreadable"

    def reserve_event(self, event, *, channel, now=None):
        key = event.get("scenario_id") if str(event.get("state", "")).upper() in EXIT_STATES else None
        key = key or event.get("event_id") or event.get("key")
        return self.reserve(
            key=key,
            channel=channel,
            state=event.get("state"),
            symbol=event.get("symbol"),
            direction=event.get("direction"),
            now=now,
        )


class ScenarioDeliveryLedger:
    """Remember which scenarios actually reached each channel.

    An EXIT/INVALIDATION is only an outbound exit alert when the matching
    TRIGGER was previously delivered on that same channel.  This prevents a
    shadow-only scenario from producing a confusing standalone exit message,
    while ensuring a delivered trigger is not left without its exit.
    """

    def __init__(self, path):
        self.path = Path(path)

    @classmethod
    def from_directory(cls, directory):
        return cls(Path(directory) / "delivered-scenarios.json")

    def _load(self):
        if not self.path.exists():
            return {"version": 1, "delivered": []}
        data = json.loads(self.path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("delivered"), list):
            raise ValueError("invalid_scenario_delivery_state")
        return data

    def _save(self, data):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + f".tmp-{os.getpid()}")
        with temporary.open("w", encoding="utf-8") as handle:
            json.dump(data, handle, allow_nan=False, ensure_ascii=False, sort_keys=True)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, self.path)

    @staticmethod
    def _identity(scenario_id, channel, kind):
        return f"{channel}:{kind}:{scenario_id}"

    def mark(self, scenario_id, *, channel, kind="TRIGGER"):
        if not scenario_id or not channel:
            return False
        identity = self._identity(scenario_id, channel, kind)
        try:
            with _file_lock(self.path):
                data = self._load()
                if identity not in data["delivered"]:
                    data["delivered"] = [*data["delivered"], identity][-5000:]
                    self._save(data)
                return True
        except (OSError, ValueError, TypeError):
            return False

    def has(self, scenario_id, *, channel, kind="TRIGGER"):
        if not scenario_id or not channel:
            return False
        try:
            with _file_lock(self.path):
                return self._identity(scenario_id, channel, kind) in self._load()["delivered"]
        except (OSError, ValueError, TypeError):
            return False
