"""Frozen VOLUME_CONFIRM_OR candidate (forward shadow only).

Rules exactly as historically tested in strategy_search_round7
(run_search7.py, protocol frozen 2026-12-20 before calculation):

- Hourly SPX bars (Yahoo ^GSPC 60m, end-stamped, NY session bars ending
  10:30-15:30). First bar of the session (09:30-10:30 NY) defines the
  opening range high/low/mid.
- The first later bar closing above the range high (long) or below the
  range low (short) is the only breakout bar considered that session;
  if its SPY volume is < 1.3x the mean SPY volume of the same bar slot
  over the prior 20 sessions, there is no signal that session.
- Target = breakout close +/- opening-range height; stop = range mid.
- Entry at the next hourly bar open (same session); a signal on the
  last bar (ending 15:30) has no entry bar and is not a trade, and an
  entry not strictly between stop and target is invalid/censored,
  exactly as the historical simulate() dropped both.
- Exit: stop before target within a bar, horizon 400 minutes, bars
  ending by 15:55 NY (in practice the last bar ends 15:30), otherwise
  the last window bar close. One signal per session at most.
- Historical warmup: the first 10 sessions of the dataset were not
  tested; the 20-session volume baseline also needs 20 prior sessions.

Approved by Suhail 2026-12-21 as the closest candidate (historical
success 60.4%, n=91, mean net +7.78 @2) for forward measurement only.
It did NOT meet his original >=64% condition; the forward gate below
is therefore a replication test at >=60%, documented as such, and a
pass still leaves the system NOT_READY with no orders and no real
money. Count starts from zero on sessions after 2026-12-21. Any rule
change resets this candidate's forward count.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / 'volume_confirm_or_frozen.json'
CANDIDATE = 'volume_confirm_or'
FROZEN_ON = '2026-12-21'
COUNT_FROM_SESSION_AFTER = '2026-12-21'
GATE_MIN_TRADES = 50
GATE_MIN_SUCCESS_RATE_NET_2 = 0.60
VOL_RATIO_MIN = 1.3
VOL_BASELINE_SESSIONS = 20
WARMUP_SESSIONS = 10
HORIZON_MINUTES = 400
NY = 'America/New_York'


def load_config():
    return json.loads(CONFIG_PATH.read_text(encoding='utf-8'))


def prepare(df):
    """Hourly bars (end-stamped index) -> NY session bars, as historical
    load(): keep bar ends with 570 < mins <= 960 (10:30-15:30 in
    practice; the 15:30-16:30 bar ends 16:30 and is excluded)."""
    out = df.copy()
    ny = out.index.tz_convert(NY)
    out['date'] = ny.date
    out['mins'] = ny.hour * 60 + ny.minute
    return out[(out.mins > 570) & (out.mins <= 960)].copy()


def detect_signals(spx_1h, spy_1h):
    """All signals in the supplied hourly history, frozen rules.

    spx_1h / spy_1h: end-stamped hourly OHLC(V) frames. Only completed
    bars must be passed in; the collector filters by receive time.
    """
    h = prepare(spx_1h)
    spy = prepare(spy_1h)
    vol = spy['volume'].reindex(h.index, method='ffill')
    base = pd.DataFrame({'date': h['date'].values, 'mins': h['mins'].values,
                         'vol': vol.values}, index=h.index)
    base['vol_base'] = base.groupby('mins')['vol'].transform(
        lambda x: x.shift(1).rolling(VOL_BASELINE_SESSIONS).mean())
    h['vol_ratio'] = base['vol'] / base['vol_base']

    dates = sorted(h['date'].unique())
    test_dates = set(dates[WARMUP_SESSIONS:])
    signals = []
    for date, g0 in h.groupby('date'):
        if date not in test_dates:
            continue
        g = g0.reset_index().rename(columns={'index': 'ts'})
        if len(g) < 4:
            continue
        first = g.iloc[0]
        hi, lo = float(first['high']), float(first['low'])
        mid = (hi + lo) / 2
        for _, r in g.iloc[1:].iterrows():
            side = 1 if r['close'] > hi else (-1 if r['close'] < lo else 0)
            if not side:
                continue
            # First breakout bar only, exactly as historical.
            if pd.notna(r['vol_ratio']) and r['vol_ratio'] >= VOL_RATIO_MIN \
                    and int(r['mins']) < 930:
                signals.append({
                    'signal_id': 'volume-confirm-or-'
                                 + pd.Timestamp(r['ts']).strftime('%Y%m%dT%H%M%SZ'),
                    'decision_ts': pd.Timestamp(r['ts']).isoformat(),
                    'session_date': str(date),
                    'side': int(side),
                    'target': float(r['close'] + side * (hi - lo)),
                    'stop': float(mid),
                    'or_high': hi,
                    'or_low': lo,
                    'vol_ratio': float(r['vol_ratio']),
                    'candidate': CANDIDATE,
                    'frozen_on': FROZEN_ON,
                    'count_from_session_after': COUNT_FROM_SESSION_AFTER,
                    'exit_rule': {'target': 'breakout_close +/- or_height',
                                  'stop': 'or_mid',
                                  'horizon_minutes': HORIZON_MINUTES,
                                  'entry': 'next_1h_bar_open'},
                    'orders_enabled': False,
                    'readiness': 'NOT_READY',
                })
            break
    return signals


def outcome(spx_1h, signal):
    """Mature one signal on hourly bars; None until the exit is known.

    Mirrors historical simulate(): entry at next bar open same session,
    invalid entry (not strictly between stop and target) is censored,
    stop checked before target inside a bar, time exit at the last
    window bar close once the full window is present.
    """
    df = prepare(spx_1h)
    ts = pd.Timestamp(signal['decision_ts'])
    side = int(signal['side'])
    target, stop = float(signal['target']), float(signal['stop'])
    after = df[(df.index > ts)
               & (df['date'].astype(str) == signal['session_date'])]
    if after.empty:
        return None
    entry = float(after.iloc[0]['open'])
    if (side == 1 and not (stop < entry < target)) or \
            (side == -1 and not (target < entry < stop)):
        return {'entry': entry, 'exit': entry, 'gross_points': None,
                'invalid_entry': True, 'exit_reason': 'invalid_entry'}
    window = after[(after.index <= ts + pd.Timedelta(minutes=HORIZON_MINUTES))
                   & (after['mins'] <= 955)]
    if window.empty:
        return None
    exit_px = None
    reason = None
    for _, b in window.iterrows():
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
    if exit_px is None:
        # Time exit only once the session's last bar (ends 15:30 NY,
        # mins 930) is present, i.e. the full historical window.
        if int(window['mins'].max()) < 930:
            return None
        exit_px, reason = float(window.iloc[-1]['close']), 'time'
    gross = float(side * (exit_px - entry))
    return {'entry': entry, 'exit': float(exit_px),
            'gross_points': gross, 'net_1': gross - 1.0,
            'net_2': gross - 2.0, 'success_net_2': bool(gross > 2.0),
            'invalid_entry': False, 'exit_reason': reason}


def summarize(signals, outcomes):
    matured = [o for o in outcomes if o.get('gross_points') is not None]
    censored = [o for o in outcomes if o.get('invalid_entry')]
    result = {
        'candidate': CANDIDATE,
        'status': 'NOT_READY',
        'orders_enabled': False,
        'frozen_on': FROZEN_ON,
        'count_from_session_after': COUNT_FROM_SESSION_AFTER,
        'signals': len(signals),
        'sessions': len({s['session_date'] for s in signals}),
        'matured': len(matured),
        'censored_invalid_entry': len(censored),
        'gate': {'min_trades': GATE_MIN_TRADES,
                 'min_success_rate_net_2': GATE_MIN_SUCCESS_RATE_NET_2,
                 'requires': 'success>=60% net@2 (replication of the '
                             'historical 60.4%; original 64% condition '
                             'was not met), mean net@2>0, split-half '
                             'mean net@2>0 both halves, largest positive '
                             'session share<=50%, session bootstrap95 '
                             'lower bound of mean net@2>0'},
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
                [groups[i] for i in rng.integers(0, len(groups), len(groups))]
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
