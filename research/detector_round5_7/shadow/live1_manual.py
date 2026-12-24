"""LIVE1: manual live-recommendation method transferred to the system.

Ordered by Suhail 2026-12-24: "transfer your success and experience to
my system". Codifies the manual method used 2026-12-23/24 (live ^GSPC
spot seconds old, trend-day read, price near day high/low, 10m + last
bar momentum, aligned 10/20m MAs, immediate decision in his format,
no entry when no clean opportunity). Protocol frozen before
computation (live1_manual_extracted/PROTOCOL.md).

Historical (consumed, NOT OOS, no real option prices): SPX 5m 60
sessions, cost 2, n=199, success 38.7% (77/199), mean net@2 -0.77,
halves -0.98/-0.56. REJECT for the 64% gate: the every-5-minutes
codification does NOT reproduce the selective manual entries. Forward
shadow measurement + alert format only if Suhail approves the merge;
NOT_READY, no orders, no real money. Count from zero on sessions
after 2026-12-24. Any rule change resets count. Gate at 50 mature
trades: success >=64% net@2, mean net@2 > 0, stability.
"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / 'live1_manual_frozen.json'
CANDIDATE = 'live1_manual'
FROZEN_ON = '2026-12-24'
COUNT_FROM_SESSION_AFTER = '2026-12-24'
GATE_MIN_TRADES = 50
GATE_MIN_SUCCESS_RATE_NET_2 = 0.64
WALLET_USD = 487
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


def alert_format(sig, spot_age_seconds=None):
    """Suhail's format; premium Limit/max set from HIS chain, never
    invented. Max debit cap = wallet; prices in 0.05 steps."""
    side_word = 'Call شراء' if sig['side'] == 1 else 'Put شراء'
    age = (f"عمر القراءة {spot_age_seconds:.0f} ثانية"
           if spot_age_seconds is not None else 'عمر القراءة غير معروف')
    return (
        f"فرصة نظيفة LIVE1: SPX الآن {sig['spot']:.2f} ({age})، "
        f"قمة اليوم {sig['day_high']:.2f} وقاعه {sig['day_low']:.2f}، "
        f"زخم 10 دقائق {sig['mom10']:+.1f}. "
        f"عقد واحد SPX {sig['strike']} {side_word} منتهي اليوم، "
        f"حد أقصى للخصم {WALLET_USD} دولارًا (المحفظة) وLimit وحد أقصى "
        f"بمضاعفات 0.05 من سلسلة عقودك، هدف SPX {sig['target']:.0f}، "
        f"وقف SPX {sig['stop']:.0f}، إلغاء قبل التنفيذ عند "
        f"{sig['invalidation']:.0f}. أرسل سلسلة العقود الآن للتثبيت، "
        f"وصورة التنفيذ بعد الدخول. تاريخيًا 38.7% صافي -0.77: "
        f"ليست إثباتًا ولا وعد ربح.")


def detect_signals(spx_5m):
    sessions = _sessions(spx_5m)
    dates = sorted(sessions)
    signals = []
    for di, date in enumerate(dates):
        if di == 0:
            continue
        day = sessions[date]
        n = len(day)
        if n < 60:
            continue
        prev_close = float(sessions[dates[di - 1]].iloc[-1]['close'])
        sess_open = float(day.iloc[0]['open'])
        busy_until = -1
        for i in range(4, n - 1):
            if i <= busy_until:
                continue
            b = day.iloc[i]
            if not (600 <= int(b['start_mins']) <= 930):
                continue
            closes = day['close'].iloc[:i + 1]
            ma10 = float(closes.iloc[-2:].mean())
            ma20 = float(closes.iloc[-4:].mean())
            mom10 = float(b['close'] - day.iloc[i - 2]['close'])
            dhi = float(day['high'].iloc[:i + 1].max())
            dlo = float(day['low'].iloc[:i + 1].min())
            c = float(b['close'])
            side = 0
            if (mom10 >= 2 and c > float(b['open'])
                    and c > float(day.iloc[i - 1]['close'])
                    and c > sess_open and c >= prev_close + 10
                    and dhi - c <= 8 and c > ma10 > ma20):
                side = 1
            elif (mom10 <= -2 and c < float(b['open'])
                    and c < float(day.iloc[i - 1]['close'])
                    and c < sess_open and c <= prev_close - 10
                    and c - dlo <= 8 and c < ma10 < ma20):
                side = -1
            if not side:
                continue
            ei = i + 1
            entry = float(day.iloc[ei]['open'])
            stop = entry - 8 * side
            target = entry + 16 * side
            strike = (math.ceil(c / 5) * 5 if side == 1
                      else math.floor(c / 5) * 5)
            decision_ts = day.iloc[i]['ts']
            sig = {
                'signal_id': 'live1-' + pd.Timestamp(decision_ts).strftime(
                    '%Y%m%dT%H%M%SZ'),
                'decision_ts': pd.Timestamp(decision_ts).isoformat(),
                'session_date': str(date),
                'side': int(side),
                'spot': c,
                'day_high': dhi,
                'day_low': dlo,
                'mom10': mom10,
                'ma10m': ma10,
                'ma20m': ma20,
                'strike': int(strike),
                'entry': entry,
                'stop': float(stop),
                'target': float(target),
                'invalidation': float(entry - 4 * side),
                'wallet_usd': WALLET_USD,
                'candidate': CANDIDATE,
                'frozen_on': FROZEN_ON,
                'count_from_session_after': COUNT_FROM_SESSION_AFTER,
                'exit_rule': {'target': 'entry+16_declared',
                              'stop': 'entry-8_declared',
                              'entry': 'next_bar_open_immediate',
                              'exit': 'stop_before_target_else_eod_close'},
                'orders_enabled': False,
                'readiness': 'NOT_READY',
            }
            sig['alert_ar'] = alert_format(sig)
            signals.append(sig)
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
