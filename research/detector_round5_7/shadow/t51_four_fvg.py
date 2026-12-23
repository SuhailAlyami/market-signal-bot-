"""Frozen T51 candidate (forward shadow only, approved by Suhail 2026-12-23).

Rules exactly as historically tested 2026-12-23 (tiktok51_extracted/
PROTOCOL.md, frozen before calculation; @qima_app28 four-FVG, only the
gap that holds its 50% midpoint with a rejection candle is traded):

- 1H blocks aggregated from SPX 5m within session (starts 09:30..14:30
  NY, block needs >=10 bars; 15:30 partial excluded from formation).
  Bullish FVG: block b-2 high < block b low, width >= 1pt,
  gap=[b-2.high, b.low], mid=50%. Bearish mirror.
- After formation block ends, first 5m touch bar: close beyond gap far
  edge = broken (no trade); close inside but beyond mid against the
  gap = ignored (no trade); close at/better than mid = hold. Then
  within next 3 bars a rejection bar (with-direction close beyond the
  touch bar extreme, no intervening close beyond mid against the gap).
- Entry: open of bar after rejection. Stop: gap far edge (risk >= 1
  else skip). Target: 2R (declared; video states none).
- One trade per gap; no overlapping position.
- Exit: stop before target within a 5m bar; else last close of session.
- Historical: 60 sessions, n=5, win 80.0% (4/5) net@2, mean net@2
  +25.25, halves -4.10/+44.82, one trade +87.96 dominates, funnel
  56 gaps / 27 touched / 5 rejections. Sample near-nonexistent:
  NOT proof, NOT OOS. Forward measurement only, no orders, no real
  money, NOT_READY. Count from zero on sessions after 2026-12-23.
  Any rule change resets count. Gate at 50 mature trades: success
  >=64% net@2, mean net@2 > 0, stability (split-half both >0,
  largest positive session share <=50%, session bootstrap95 lower
  bound >0).
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / 't51_four_fvg_frozen.json'
CANDIDATE = 't51_four_fvg'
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


def _exit(day, ei, entry, stop, target, side):
    """(exit_px, reason, exit_idx) or None if still open/incomplete."""
    for j in range(ei, len(day)):
        b = day.iloc[j]
        if side == 1:
            if b['low'] <= stop:
                return float(stop), 'stop', j
            if b['high'] >= target:
                return float(target), 'target', j
        else:
            if b['high'] >= stop:
                return float(stop), 'stop', j
            if b['low'] <= target:
                return float(target), 'target', j
    if int(day['start_mins'].max()) < 955:
        return None
    return float(day.iloc[-1]['close']), 'eod', len(day) - 1


def detect_signals(spx_5m):
    sessions = _sessions(spx_5m)
    signals = []
    for date in sorted(sessions):
        day = sessions[date]
        n = len(day)
        blocks = []
        for s in range(570, 900, 60):
            bars = day[(day['start_mins'] >= s) & (day['start_mins'] < s + 60)]
            # Formation only from a completed block: its last 5m bar
            # (start s+55) must exist, matching the historical test.
            if len(bars) < 10 or int(bars['start_mins'].max()) < s + 55:
                blocks.append(None)
                continue
            blocks.append({'start': s, 'high': float(bars['high'].max()),
                           'low': float(bars['low'].min())})
        gaps = []
        for bi in range(2, len(blocks)):
            a, b = blocks[bi - 2], blocks[bi]
            if not a or not b:
                continue
            if b['low'] - a['high'] >= 1:
                gaps.append({'side': 1, 'bot': a['high'], 'top': b['low'],
                             'formed_end': b['start'] + 60})
            if a['low'] - b['high'] >= 1:
                gaps.append({'side': -1, 'bot': b['high'], 'top': a['low'],
                             'formed_end': b['start'] + 60})
        busy_until = -1
        for g in sorted(gaps, key=lambda x: x['formed_end']):
            side, bot, top = g['side'], g['bot'], g['top']
            mid = (bot + top) / 2
            ti = None
            for j in range(n):
                if day.iloc[j]['start_mins'] < g['formed_end']:
                    continue
                if side == 1 and day.iloc[j]['low'] <= top:
                    ti = j
                    break
                if side == -1 and day.iloc[j]['high'] >= bot:
                    ti = j
                    break
            if ti is None:
                continue
            tc = float(day.iloc[ti]['close'])
            broken = tc < bot if side == 1 else tc > top
            hold = tc >= mid if side == 1 else tc <= mid
            if broken or not hold:
                continue
            ri = None
            for j in range(ti + 1, min(n - 1, ti + 4)):
                b = day.iloc[j]
                if side == 1:
                    if b['close'] < mid:
                        break
                    if b['close'] > b['open'] and \
                            b['close'] > day.iloc[ti]['high']:
                        ri = j
                        break
                else:
                    if b['close'] > mid:
                        break
                    if b['close'] < b['open'] and \
                            b['close'] < day.iloc[ti]['low']:
                        ri = j
                        break
            if ri is None:
                continue
            ei = ri + 1
            if ei >= n or ei <= busy_until:
                continue
            entry = float(day.iloc[ei]['open'])
            stop = bot if side == 1 else top
            risk = (entry - stop) if side == 1 else (stop - entry)
            if risk < 1:
                continue
            target = entry + 2 * risk if side == 1 else entry - 2 * risk
            decision_ts = day.iloc[ri]['ts']
            signals.append({
                'signal_id': 't51-' + pd.Timestamp(decision_ts).strftime(
                    '%Y%m%dT%H%M%SZ'),
                'decision_ts': pd.Timestamp(decision_ts).isoformat(),
                'session_date': str(date),
                'side': int(side),
                'entry': entry,
                'stop': float(stop),
                'target': float(target),
                'gap_bottom': float(bot),
                'gap_top': float(top),
                'gap_mid': float(mid),
                'candidate': CANDIDATE,
                'frozen_on': FROZEN_ON,
                'count_from_session_after': COUNT_FROM_SESSION_AFTER,
                'exit_rule': {'target': '2R_declared',
                              'stop': 'gap_far_edge',
                              'entry': 'open_bar_after_rejection',
                              'exit': 'stop_before_target_else_eod_close'},
                'orders_enabled': False,
                'readiness': 'NOT_READY',
            })
            ex = _exit(day, ei, entry, stop, target, side)
            busy_until = ex[2] if ex else n - 1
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
    side = int(signal['side'])
    entry = float(signal['entry'])
    stop, target = float(signal['stop']), float(signal['target'])
    ts = pd.Timestamp(signal['decision_ts'])
    after = day[day['ts'] > ts]
    if after.empty:
        return None
    ei = int(after.index[0])
    ex = _exit(day, ei, entry, stop, target, side)
    if ex is None:
        later_session = any(str(d) > date for d in sessions)
        if not later_session:
            return None
        ex = (float(day.iloc[-1]['close']), 'eod', len(day) - 1)
    exit_px, reason, _ = ex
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
