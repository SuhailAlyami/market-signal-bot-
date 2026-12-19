"""Frozen TikTok 3-timeframe order-block candidate (forward shadow only).

Rules exactly as historically tested in tiktok_strategy_history/run_history.py:
prior-day high/low midpoint bias + last completed 1h bar (EMA9 + candle
direction) confirmation + 15m order-block retest, stop beyond the zone
(0.02% buffer), target 2R, 120-minute / 15:45 NY time exit, entry at the
next 5m bar open, 60-minute signal spacing, each order block used once,
decision window 10:00-15:00 NY. No tuning after freeze; any change
resets this candidate's forward count. No orders; NOT_READY until the
50-trade gate is judged.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / 'tiktok_ob_frozen.json'
CANDIDATE = 'tiktok_3tf_order_block'
FROZEN_ON = '2026-12-19'
COUNT_FROM_SESSION_AFTER = '2026-12-19'
GATE_MIN_TRADES = 50
GATE_MIN_SUCCESS_RATE_NET_2 = 0.64
NY = 'America/New_York'


def load_config():
    return json.loads(CONFIG_PATH.read_text(encoding='utf-8'))


def prepare(spx):
    """5m bars (end-stamped index) -> session bars with NY date/mins."""
    df = spx.copy()
    ny = df.index.tz_convert(NY)
    df['date'] = ny.date
    df['mins'] = ny.hour * 60 + ny.minute
    return df[(df.mins > 570) & (df.mins <= 960)]


def _agg(df, minutes):
    d = df.copy()
    d['bucket'] = ((d.mins - 570 - 1) // minutes)
    g = d.groupby(['date', 'bucket'])
    out = g.agg(open=('open', 'first'), high=('high', 'max'),
                low=('low', 'min'), close=('close', 'last'),
                end_mins=('mins', 'max')).reset_index()
    end_ts = {}
    for ts, row in df.iterrows():
        end_ts[(row.date, row.mins)] = ts
    out['end_ts'] = [end_ts.get((r.date, r.end_mins)) for r in out.itertuples()]
    return out.dropna(subset=['end_ts']).sort_values('end_ts').reset_index(drop=True)


def detect_signals(spx):
    """All signals in the supplied 5m history, frozen rules, no lookahead
    beyond the retest bar close (entry is the next 5m open)."""
    spx = prepare(spx)
    dates = sorted(spx.date.unique())
    if len(dates) < 2:
        return []
    test_dates = dates[1:]
    daily = spx.groupby('date').agg(ph=('high', 'max'), pl=('low', 'min'))
    daily['pdh'] = daily.ph.shift(1)
    daily['pdl'] = daily.pl.shift(1)
    h1 = _agg(spx, 60)
    h1['ema9'] = h1.close.ewm(span=9, adjust=False).mean()
    h1['bull'] = h1.close > h1.open
    m15 = _agg(spx, 15)

    signals = []
    used_ob = set()
    last_sig = None
    for i in range(3, len(m15)):
        c = m15.iloc[i]
        if c.date not in test_dates:
            continue
        body = abs(c.close - c.open) / c.close
        if body < 0.0005:
            continue
        prior = m15.iloc[i - 3:i]
        side = 0
        if c.close > prior.high.max() and c.close > c.open:
            side = 1
        elif c.close < prior.low.min() and c.close < c.open:
            side = -1
        if side == 0:
            continue
        ob = None
        ob_idx = None
        for j in range(i - 1, i - 4, -1):
            b = m15.iloc[j]
            if side == 1 and b.close < b.open:
                ob, ob_idx = b, j
                break
            if side == -1 and b.close > b.open:
                ob, ob_idx = b, j
                break
        if ob is None or ob_idx in used_ob:
            continue
        zone_hi, zone_lo = float(ob.high), float(ob.low)
        for j in range(i + 1, min(i + 9, len(m15))):
            r = m15.iloc[j]
            if r.date != c.date:
                break
            if side == 1:
                hit = r.low <= zone_hi and r.close >= zone_lo and r.close > r.open
            else:
                hit = r.high >= zone_lo and r.close <= zone_hi and r.close < r.open
            if not hit:
                continue
            if not (600 <= r.end_mins <= 900):
                break
            pdh, pdl = daily.loc[r.date, 'pdh'], daily.loc[r.date, 'pdl']
            if pd.isna(pdh):
                break
            mid = (pdh + pdl) / 2
            if side == 1 and not r.close > mid:
                break
            if side == -1 and not r.close < mid:
                break
            h = h1[h1.end_ts <= r.end_ts]
            if h.empty:
                break
            lh = h.iloc[-1]
            if side == 1 and not (lh.close > lh.ema9 and lh.bull):
                break
            if side == -1 and not (lh.close < lh.ema9 and not lh.bull):
                break
            if last_sig is not None and r.end_ts < last_sig + pd.Timedelta(minutes=60):
                break
            used_ob.add(ob_idx)
            last_sig = r.end_ts
            signals.append({
                'signal_id': 'tiktok-ob-' + pd.Timestamp(r.end_ts).strftime('%Y%m%dT%H%M%SZ'),
                'decision_ts': pd.Timestamp(r.end_ts).isoformat(),
                'session_date': str(r.date),
                'side': int(side),
                'zone_hi': zone_hi,
                'zone_lo': zone_lo,
                'candidate': CANDIDATE,
                'frozen_on': FROZEN_ON,
                'count_from_session_after': COUNT_FROM_SESSION_AFTER,
                'exit_rule': {'stop': 'beyond_zone_0.02pct', 'target_r': 2.0,
                              'time_minutes': 120, 'last_exit_mins_ny': 945},
                'orders_enabled': False,
                'readiness': 'NOT_READY',
            })
            break
    return signals


def outcome(spx, signal):
    """Mature one signal on 5m bars; None until the exit window completes."""
    df = prepare(spx)
    ts = pd.Timestamp(signal['decision_ts'])
    side = int(signal['side'])
    after = df[(df.index > ts) & (df.date.astype(str) == signal['session_date'])]
    if after.empty:
        return None
    entry = float(after.iloc[0].open)
    stop = signal['zone_lo'] * 0.9998 if side == 1 else signal['zone_hi'] * 1.0002
    risk = abs(entry - stop)
    if risk <= 0:
        return {'entry': entry, 'exit': entry, 'gross_points': 0.0,
                'net_1': -1.0, 'net_2': -2.0, 'success_net_2': False,
                'exit_reason': 'invalid_risk'}
    target = entry + side * 2 * risk
    window = after[(after.index <= ts + pd.Timedelta(minutes=120))
                   & (after.mins <= 945)]
    if window.empty:
        return None
    exit_px = None
    reason = None
    for _, b in window.iterrows():
        if side == 1:
            if b.low <= stop:
                exit_px, reason = stop, 'stop'
                break
            if b.high >= target:
                exit_px, reason = target, 'target_2r'
                break
        else:
            if b.high >= stop:
                exit_px, reason = stop, 'stop'
                break
            if b.low <= target:
                exit_px, reason = target, 'target_2r'
                break
    if exit_px is None:
        # Time exit only once the full window is present in the data:
        # last required bar ends at min(decision+120m, 15:45 NY).
        ny_ts = ts.tz_convert(NY)
        limit_mins = min(ny_ts.hour * 60 + ny_ts.minute + 120, 945)
        if int(window.mins.max()) < limit_mins:
            return None
        exit_px, reason = float(window.iloc[-1].close), 'time'
    gross = float(side * (exit_px - entry))
    return {'entry': entry, 'exit': float(exit_px), 'stop': float(stop),
            'target': float(target), 'gross_points': gross,
            'net_1': gross - 1.0, 'net_2': gross - 2.0,
            'success_net_2': bool(gross > 2.0), 'exit_reason': reason}


def summarize(signals, outcomes):
    matured = [o for o in outcomes if o.get('gross_points') is not None]
    result = {
        'candidate': CANDIDATE,
        'status': 'NOT_READY',
        'orders_enabled': False,
        'frozen_on': FROZEN_ON,
        'count_from_session_after': COUNT_FROM_SESSION_AFTER,
        'signals': len(signals),
        'sessions': len({s['session_date'] for s in signals}),
        'matured': len(matured),
        'gate': {'min_trades': GATE_MIN_TRADES,
                 'min_success_rate_net_2': GATE_MIN_SUCCESS_RATE_NET_2,
                 'requires': 'success>=64% net@2, mean net@2>0, stability'},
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
        # Stability: split-half mean net@2 and largest-session share.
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
        stable = bool(
            len(halves) == 2
            and all(h['mean_net_2'] > 0 for h in halves)
            and (result['largest_positive_session_share'] is not None
                 and result['largest_positive_session_share'] <= 0.5))
        result['stable'] = stable
        if result['gate_judged']:
            result['gate_pass'] = bool(
                result['success_rate_net_2'] >= GATE_MIN_SUCCESS_RATE_NET_2
                and result['mean_net_2'] > 0 and stable)
    return result
