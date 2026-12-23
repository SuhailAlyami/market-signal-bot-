"""Frozen T48 candidate (forward shadow only, approved by Suhail 2026-12-23).

Rules exactly as historically tested 2026-12-23 (tiktok48_extracted/
PROTOCOL.md, frozen before calculation; @qima_app28 prior-day sweep fade):

- Levels: prior session high (PH) and low (PL) from SPX 5m bars.
- Hourly bars aggregated from 5m aligned to 09:30 NY (12 bars each, last
  partial). First hourly bar of the day that wicks beyond PH and closes
  back inside (close < PH) -> short; mirror at PL -> long. First such
  signal of the day only.
- Entry: open of first 5m bar after the signal hour closes; invalid if
  not strictly between stop and target (censored, as in the test).
- Stop: sweep extreme (hourly high for short / hourly low for long).
- Target: opposite prior level (PL for short / PH for long).
- Exit: stop before target within a 5m bar; else last close of session.
- Historical: 60 sessions, n=28, win 53.6% (15/28) net@2, mean net@2
  +9.39, halves +9.93/+8.86, bootstrap [-2.96,+22.24] crosses zero.
  Below Suhail's 64% gate and n<50: NOT proof, NOT OOS. Forward
  measurement only, no orders, no real money, NOT_READY. Count from
  zero on sessions after 2026-12-23. Any rule change resets count.
  Gate at 50 mature trades: success >=64% net@2, mean net@2 > 0,
  stability (split-half both >0, largest positive session share <=50%,
  session bootstrap95 lower bound >0).
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / 't48_sweep_fade_frozen.json'
CANDIDATE = 't48_sweep_fade'
FROZEN_ON = '2026-12-23'
COUNT_FROM_SESSION_AFTER = '2026-12-23'
GATE_MIN_TRADES = 50
GATE_MIN_SUCCESS_RATE_NET_2 = 0.64
NY = 'America/New_York'


def load_config():
    return json.loads(CONFIG_PATH.read_text(encoding='utf-8'))


def prepare(df):
    """End-stamped 5m bars -> NY session bars with start minute."""
    out = df.copy()
    ny = out.index.tz_convert(NY)
    out['date'] = ny.date
    out['start_mins'] = ny.hour * 60 + ny.minute - 5
    return out[(out.start_mins >= 570) & (out.start_mins < 960)].copy()


def _sessions(df):
    h = prepare(df)
    return {d: g.reset_index().rename(columns={'index': 'ts'})
            for d, g in h.groupby('date')}


def detect_signals(spx_5m):
    sessions = _sessions(spx_5m)
    days = sorted(sessions)
    signals = []
    for di in range(1, len(days)):
        prev, day = sessions[days[di - 1]], sessions[days[di]]
        ph = float(prev['high'].max())
        pl = float(prev['low'].min())
        day = day.assign(bucket=(day['start_mins'] - 570) // 60)
        signal = None
        for bk, g in day.groupby('bucket'):
            # Only completed hourly buckets: 12 bars, or the last partial
            # bucket once the session's final bar (ending 16:00) exists.
            complete = len(g) == 12 or (
                bk == 6 and int(day['start_mins'].max()) == 955)
            if not complete:
                continue
            hh, ll = float(g['high'].max()), float(g['low'].min())
            close = float(g.iloc[-1]['close'])
            entry_idx = int(g.index[-1]) + 1
            if hh > ph and close < ph:
                signal = (-1, hh, pl, entry_idx, g.iloc[-1]['ts'])
                break
            if ll < pl and close > pl:
                signal = (1, ll, ph, entry_idx, g.iloc[-1]['ts'])
                break
        if not signal:
            continue
        side, stop, target, entry_idx, decision_ts = signal
        if entry_idx >= len(day):
            continue
        signals.append({
            'signal_id': 't48-' + pd.Timestamp(decision_ts).strftime(
                '%Y%m%dT%H%M%SZ'),
            'decision_ts': pd.Timestamp(decision_ts).isoformat(),
            'session_date': str(days[di]),
            'side': int(side),
            'stop': float(stop),
            'target': float(target),
            'prior_high': ph,
            'prior_low': pl,
            'candidate': CANDIDATE,
            'frozen_on': FROZEN_ON,
            'count_from_session_after': COUNT_FROM_SESSION_AFTER,
            'exit_rule': {'target': 'opposite_prior_level',
                          'stop': 'sweep_extreme',
                          'entry': 'open_first_5m_after_signal_hour',
                          'exit': 'stop_before_target_else_eod_close'},
            'orders_enabled': False,
            'readiness': 'NOT_READY',
        })
    return signals


def outcome(spx_5m, signal):
    sessions = _sessions(spx_5m)
    date = signal['session_date']
    day = None
    for d, g in sessions.items():
        if str(d) == date:
            day = g
            break
    if day is None:
        return None
    ts = pd.Timestamp(signal['decision_ts'])
    side = int(signal['side'])
    target, stop = float(signal['target']), float(signal['stop'])
    after = day[day['ts'] > ts]
    if after.empty:
        return None
    entry = float(after.iloc[0]['open'])
    if (side == 1 and not (stop < entry < target)) or \
            (side == -1 and not (target < entry < stop)):
        return {'entry': entry, 'exit': entry, 'gross_points': None,
                'invalid_entry': True, 'exit_reason': 'invalid_entry'}
    for _, b in after.iterrows():
        if side == 1:
            if b['low'] <= stop:
                exit_px, reason = stop, 'stop'
                break
            if b['high'] >= target:
                exit_px, reason = target, 'target'
                break
        else:
            if b['high'] >= stop:
                exit_px, reason = stop, 'stop'
                break
            if b['low'] <= target:
                exit_px, reason = target, 'target'
                break
    else:
        # EOD exit only once the session is complete.
        later_session = any(str(d) > date for d in sessions)
        if int(day['start_mins'].max()) < 955 and not later_session:
            return None
        exit_px, reason = float(day.iloc[-1]['close']), 'eod'
    gross = float(side * (exit_px - entry))
    return {'entry': entry, 'exit': float(exit_px),
            'gross_points': gross, 'net_1': gross - 1.0,
            'net_2': gross - 2.0, 'success_net_2': bool(gross > 2.0),
            'invalid_entry': False, 'exit_reason': reason}


def summarize(signals, outcomes):
    matured = [o for o in outcomes if o.get('gross_points') is not None]
    censored = [o for o in outcomes if o.get('invalid_entry')]
    result = {
        'candidate': CANDIDATE, 'status': 'NOT_READY',
        'orders_enabled': False, 'frozen_on': FROZEN_ON,
        'count_from_session_after': COUNT_FROM_SESSION_AFTER,
        'signals': len(signals),
        'sessions': len({s['session_date'] for s in signals}),
        'matured': len(matured),
        'censored_invalid_entry': len(censored),
        'gate': {'min_trades': GATE_MIN_TRADES,
                 'min_success_rate_net_2': GATE_MIN_SUCCESS_RATE_NET_2,
                 'requires': 'success>=64% net@2, mean net@2>0, split-half '
                             'mean net@2>0 both halves, largest positive '
                             'session share<=50%, session bootstrap95 lower '
                             'bound of mean net@2>0'},
        'gate_judged': bool(len(matured) >= GATE_MIN_TRADES),
        'gate_pass': False,
    }
    if matured:
        gross = np.array([o['gross_points'] for o in matured], dtype=float)
        successes = int(np.sum(gross > 2.0))
        result.update({
            'successes_net_2': successes,
            'success_rate_net_2': float(successes / len(matured)),
            'mean_net_1': float(np.mean(gross - 1.0)),
            'mean_net_2': float(np.mean(gross - 2.0)),
            'total_net_1': float(np.sum(gross - 1.0)),
            'total_net_2': float(np.sum(gross - 2.0)),
        })
        ordered = sorted(matured, key=lambda o: o.get('session_date', ''))
        half = len(ordered) // 2
        halves = []
        for part in (ordered[:half], ordered[half:]):
            if part:
                g = np.array([o['gross_points'] for o in part], dtype=float)
                halves.append({'n': len(part),
                               'success_rate_net_2': float(np.mean(g > 2.0)),
                               'mean_net_2': float(np.mean(g - 2.0))})
        result['split_half'] = halves
        by_session = {}
        for o in matured:
            by_session[o.get('session_date', '')] = (
                by_session.get(o.get('session_date', ''), 0.0)
                + o['gross_points'] - 2.0)
        pos = sum(v for v in by_session.values() if v > 0)
        result['largest_positive_session_share'] = (
            float(max(by_session.values()) / pos) if pos > 0 else None)
        dates = sorted(by_session)
        if len(dates) >= 2:
            groups = [np.array([o['gross_points'] - 2.0 for o in matured
                                 if o['session_date'] == d]) for d in dates]
            rng = np.random.default_rng(42)
            boots = [np.concatenate(
                [groups[i] for i in rng.integers(0, len(groups), len(groups))],
            ).mean() for _ in range(3000)]
            result['bootstrap95_mean_net_2'] = [
                float(np.quantile(boots, .025)),
                float(np.quantile(boots, .975))]
        stable = bool(
            len(halves) == 2
            and all(hh['mean_net_2'] > 0 for hh in halves)
            and (result['largest_positive_session_share'] is not None
                 and result['largest_positive_session_share'] <= 0.5)
            and result.get('bootstrap95_mean_net_2', [0])[0] > 0)
        result['stable'] = stable
        if result['gate_judged']:
            result['gate_pass'] = bool(
                result['success_rate_net_2'] >= GATE_MIN_SUCCESS_RATE_NET_2
                and result['mean_net_2'] > 0 and stable)
    return result
