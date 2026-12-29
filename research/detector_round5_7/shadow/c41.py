"""Frozen C4.1 composite candidate (forward shadow only).

Approved by Suhail 2026-12-29. Rules exactly as historically tested
2026-12-29 (composite_c4/PROTOCOL.md frozen before calculation):
HUNTER9 framework plus one retained success element, P2 rebound.

- Hourly SPX bars (Yahoo ^GSPC 60m, end-stamped, NY session bars ending
  10:30-15:30). First bar (09:30-10:30 NY) defines opening range hi/lo/mid.
- First later bar closing outside the range is the only breakout bar
  considered that session. Nine votes: the eight HUNTER9 votes (VOLUME,
  CREDIT, COPPER, HIGH_BETA, SECTOR, VIX_REGIME, N6, T26_MOMENTUM) plus
  P2_REBOUND (prior-session SPX return <= -0.8% from hourly daily closes
  and side long). Signal iff score >= 5 of 9.
- Target = breakout close +/- 0.5 * opening-range height; stop = range mid.
- Entry next hourly bar open same session; invalid entry censored; exit
  stop before target, horizon 400m, else last window bar close.
- Historical: 491 test sessions, n=89, win 73.0% (65/89) net@2,
  mean net@2 +8.11, halves +4.23/+12.86, folds 5/5, bootstrap [+3.88,+12.26].
  WARNING: consumed period, greedy selection of 1 element from 8 on the
  same data: selection-inflated, NOT proof, NOT OOS. Forward measurement
  only, no orders, no real money, NOT_READY. Count from zero on sessions
  after 2026-12-29. Any rule change resets count. HUNTER9 frozen candidate
  and its count are untouched.
"""
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / 'c41_frozen.json'
CANDIDATE = 'c41'
FROZEN_ON = '2026-12-29'
COUNT_FROM_SESSION_AFTER = '2026-12-29'
GATE_MIN_TRADES = 50
GATE_MIN_SUCCESS_RATE_NET_2 = 0.64
SCORE_MIN = 5
TARGET_MULT = 0.5
HORIZON_MINUTES = 400
WARMUP_SESSIONS = 10
NY = 'America/New_York'
CONFIRMERS = ['HYG', 'TLT', 'XLK', 'XLF', 'CPER', 'SPHB', 'SPLV']


def load_config():
    return json.loads(CONFIG_PATH.read_text(encoding='utf-8'))


def prepare(df):
    out = df.copy()
    ny = out.index.tz_convert(NY)
    out['date'] = ny.date
    out['mins'] = ny.hour * 60 + ny.minute
    return out[(out.mins > 570) & (out.mins <= 960)].copy()


def _day_ret(df):
    prev = df.groupby('date')['close'].last().shift(1)
    return df['close'] / df['date'].map(prev) - 1


def detect_signals(spx_1h, spy_1h, confirmers, vix_prior_close):
    """confirmers: dict sym->hourly frame; vix_prior_close: Series indexed
    by session date = prior session VIX close (already shifted)."""
    h = prepare(spx_1h)
    spy = prepare(spy_1h)
    vol = spy['volume'].reindex(h.index, method='ffill')
    base = pd.DataFrame({'date': h['date'].values, 'mins': h['mins'].values,
                         'vol': vol.values}, index=h.index)
    base['vol_base'] = base.groupby('mins')['vol'].transform(
        lambda x: x.shift(1).rolling(20).mean())
    h['vol_ratio'] = base['vol'] / base['vol_base']
    for sym in CONFIRMERS:
        cdf = prepare(confirmers[sym])
        h[f'ret_{sym}'] = _day_ret(cdf).reindex(h.index, method='ffill')
    h['prior20max'] = h['close'].shift(1).rolling(20).max()
    h['prior20min'] = h['close'].shift(1).rolling(20).min()
    daily_close = h.groupby('date')['close'].last()
    prior_ret = (daily_close / daily_close.shift(1) - 1).shift(1)

    dates = sorted(h['date'].unique())
    test_dates = set(dates[WARMUP_SESSIONS:])
    bymonth = defaultdict(list)
    for d in dates:
        bymonth[(d.year, d.month)].append(d)
    n6 = set()
    for ds in bymonth.values():
        n6.add(ds[-1])
        n6.update(ds[:3])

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
        height = hi - lo
        for _, r in g.iloc[1:].iterrows():
            side = 1 if r['close'] > hi else (-1 if r['close'] < lo else 0)
            if not side:
                continue
            v = {}
            v['VOLUME'] = bool(pd.notna(r['vol_ratio']) and r['vol_ratio'] >= 1.3)
            v['CREDIT'] = bool(np.sign(r['ret_HYG']) == side
                               and np.sign(r['ret_TLT']) == -side)
            v['COPPER'] = bool(np.sign(r['ret_CPER']) == side)
            v['HIGH_BETA'] = bool((side == 1 and r['ret_SPHB'] > r['ret_SPLV'])
                                  or (side == -1 and r['ret_SPHB'] < r['ret_SPLV']))
            v['SECTOR'] = bool(np.sign(r['ret_XLK']) == side
                               and np.sign(r['ret_XLF']) == side)
            vixp = vix_prior_close.get(date) if hasattr(vix_prior_close, 'get') else None
            v['VIX_REGIME'] = bool(vixp is not None and pd.notna(vixp) and vixp >= 20)
            v['N6'] = bool(date in n6 and side == 1)
            v['T26_MOMENTUM'] = bool(pd.notna(r['prior20max']) and (
                (side == 1 and r['close'] > r['prior20max'])
                or (side == -1 and r['close'] < r['prior20min'])))
            pret = prior_ret.get(date)
            v['P2_REBOUND'] = bool(pret is not None and pd.notna(pret)
                                   and pret <= -0.008 and side == 1)
            score = int(sum(v.values()))
            if score >= SCORE_MIN:
                signals.append({
                    'signal_id': 'c41-'
                                 + pd.Timestamp(r['ts']).strftime('%Y%m%dT%H%M%SZ'),
                    'decision_ts': pd.Timestamp(r['ts']).isoformat(),
                    'session_date': str(date),
                    'side': int(side),
                    'score': score,
                    'votes': {k: int(x) for k, x in v.items()},
                    'target': float(r['close'] + side * TARGET_MULT * height),
                    'stop': float(mid),
                    'or_high': hi, 'or_low': lo,
                    'candidate': CANDIDATE,
                    'frozen_on': FROZEN_ON,
                    'count_from_session_after': COUNT_FROM_SESSION_AFTER,
                    'exit_rule': {'target': 'breakout_close +/- 0.5*or_height',
                                  'stop': 'or_mid',
                                  'horizon_minutes': HORIZON_MINUTES,
                                  'entry': 'next_1h_bar_open'},
                    'orders_enabled': False,
                    'readiness': 'NOT_READY',
                })
            break
    return signals


def outcome(spx_1h, signal):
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
        # Time exit once window is complete: last bar present, or a later
        # session exists (historical simulate time-exited at last window
        # bar even when the session's last bar was missing from data).
        later_session = bool((df['date'].astype(str) > signal['session_date']).any())
        if int(window['mins'].max()) < 930 and not later_session:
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
