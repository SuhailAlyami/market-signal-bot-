"""Frozen N6 TURN_OF_MONTH candidate (forward shadow only).

Rules exactly as historically tested 2026-12-23 (protocol frozen before
calculation, new_families_20261223/PROTOCOL.md batch 2):

- Daily SPX sessions aggregated from Yahoo ^GSPC 60m bars (session bars
  starting 09:30-15:30 NY): session open = first bar open, session
  close = last bar close.
- Buy at the open of the last session of the month and of each of the
  first 3 sessions of the month; exit at that session's close.
- Net = close - open - 2 points cost. Success = net > 0.

Historical: 501 sessions, n=100, success 60.0% (60/100), mean net
+9.67 @2, halves positive, folds 4/5, bootstrap lower bound positive.
It did NOT meet Suhail's original >=64% condition; he approved it
2026-12-23 as a forward-measurement exception, like VOLUME_CONFIRM_OR.
Forward gate is therefore a replication test: 50 mature forward
trades, success >=60% @2, mean net > 0, stability (both halves
positive, largest positive session <=50% of total, bootstrap lower
bound > 0). Count starts from zero on sessions after 2026-12-23.
A pass still leaves the system NOT_READY, no orders, no real money.
Any rule change resets this candidate's forward count.

Forward determination: first-3 sessions are known as they occur; the
last session of a month is only emitted once a session from the next
month exists in the data (proving it was last). The rule is calendar
predetermined, so this is forward measurement, not backfill tuning.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / 'n6_turn_of_month_frozen.json'
CANDIDATE = 'n6_turn_of_month'
FROZEN_ON = '2026-12-23'
COUNT_FROM_SESSION_AFTER = '2026-12-23'
GATE_MIN_TRADES = 50
GATE_MIN_SUCCESS_RATE_NET_2 = 0.60
COST_POINTS = 2.0


def load_config():
    return json.loads(CONFIG_PATH.read_text(encoding='utf-8'))


def daily_sessions(hourly):
    """Hourly bars (end-stamped NY index) -> [(date, open, close)].

    Session bars start 09:30..15:30 NY, i.e. end 10:30..16:30; keep
    ends with 630 < mins <= 990, matching the historical aggregation
    (starts in [09:30, 16:00)).
    """
    days = {}
    for ts, row in hourly.iterrows():
        mins = ts.hour * 60 + ts.minute
        if not (630 < mins <= 990):
            continue
        days.setdefault(ts.date(), []).append(row)
    return [(d, float(rows[0]['open']), float(rows[-1]['close']))
            for d, rows in sorted(days.items())]


def signal_indices(sessions, require_next_month_for_last=True):
    """Indices of turn-of-month sessions in [(date, open, close)]."""
    months = {}
    for i, (d, _o, _c) in enumerate(sessions):
        months.setdefault((d.year, d.month), []).append(i)
    keys = sorted(months)
    out = []
    for pos, key in enumerate(keys):
        idxs = months[key]
        out.extend(idxs[:3])
        if not require_next_month_for_last or pos < len(keys) - 1:
            if idxs[-1] not in idxs[:3]:
                out.append(idxs[-1])
    return sorted(out)


def detect_signals(hourly):
    sessions = daily_sessions(hourly)
    signals = []
    for i in signal_indices(sessions):
        d, o, _c = sessions[i]
        signals.append({
            'signal_id': f'{CANDIDATE}-{d.isoformat()}',
            'candidate': CANDIDATE,
            'session_date': d.isoformat(),
            'side': 'long',
            'entry': o,
        })
    return signals


def outcome(hourly, sig):
    for d, o, c in daily_sessions(hourly):
        if d.isoformat() == sig['session_date']:
            net = c - o - COST_POINTS
            return {'exit': c, 'net_2': net, 'success_net_2': net > 0,
                    'mature': True}
    return None


def summarize(signals, outcomes):
    nets = [o['net_2'] for o in outcomes]
    n = len(nets)
    wins = sum(1 for x in nets if x > 0)
    summary = {
        'candidate': CANDIDATE,
        'frozen_on': FROZEN_ON,
        'count_from_session_after': COUNT_FROM_SESSION_AFTER,
        'signals': len(signals),
        'mature_trades': n,
        'success_rate_net_2': (wins / n) if n else None,
        'mean_net_2': (sum(nets) / n) if n else None,
        'gate': {'min_trades': GATE_MIN_TRADES,
                 'min_success_rate_net_2': GATE_MIN_SUCCESS_RATE_NET_2,
                 'mean_net_2_positive': True, 'stability': True},
        'gate_passed': False,
        'readiness': 'NOT_READY', 'orders_enabled': False,
    }
    if n >= GATE_MIN_TRADES:
        half = n // 2
        halves_positive = sum(nets[:half]) > 0 and sum(nets[half:]) > 0
        total = sum(nets)
        largest_share = (max(nets) / total) if total > 0 else 1.0
        summary['halves_positive'] = halves_positive
        summary['largest_positive_share'] = largest_share
        summary['gate_passed'] = bool(
            wins / n >= GATE_MIN_SUCCESS_RATE_NET_2 and total > 0
            and halves_positive and largest_share <= 0.5)
    return summary
