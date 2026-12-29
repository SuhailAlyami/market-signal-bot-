#!/usr/bin/env python3
"""Forward-shadow collector: delayed Yahoo bars, frozen model, no orders.

SPXW bid/ask is recorded as unavailable unless a lawful source is added;
this script never invents option quotes or calls delayed data live.
"""
import argparse, json, sys, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
import numpy as np
import pandas as pd
import requests
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent
REVIEW = ROOT.parent
RAW = ROOT / 'data' / 'raw'
DECISIONS = ROOT / 'data' / 'decisions.jsonl'
OUTCOMES = ROOT / 'data' / 'outcomes.jsonl'
RUNS = ROOT / 'data' / 'runs.jsonl'
SUMMARY = ROOT / 'data' / 'summary.json'
sys.path.insert(0, str(REVIEW / 'rebuild'))
import run_rebuild as rb  # noqa: E402
sys.path.insert(0, str(ROOT))
import h2h6  # noqa: E402
import h4h6  # noqa: E402
import h4h7  # noqa: E402
import h4h9  # noqa: E402
import h4h10  # noqa: E402
import h4h11  # noqa: E402
import tiktok_ob  # noqa: E402
import volume_confirm_or  # noqa: E402
import n6_turn_of_month  # noqa: E402
import hunter3  # noqa: E402
import hunter9  # noqa: E402
import c41  # noqa: E402
import t48_sweep_fade  # noqa: E402
import t51_four_fvg  # noqa: E402
import live1_manual  # noqa: E402

H2H6_SIGNALS = ROOT / 'data' / 'h2h6_signals.jsonl'
H2H6_OUTCOMES = ROOT / 'data' / 'h2h6_outcomes.jsonl'
H2H6_SUMMARY = ROOT / 'data' / 'h2h6_summary.json'
H4H6_SIGNALS = ROOT / 'data' / 'h4h6_signals.jsonl'
H4H6_OUTCOMES = ROOT / 'data' / 'h4h6_outcomes.jsonl'
H4H6_SUMMARY = ROOT / 'data' / 'h4h6_summary.json'
H4H7_SIGNALS = ROOT / 'data' / 'h4h7_signals.jsonl'
H4H7_OUTCOMES = ROOT / 'data' / 'h4h7_outcomes.jsonl'
H4H7_SUMMARY = ROOT / 'data' / 'h4h7_summary.json'
H4H9_SIGNALS = ROOT / 'data' / 'h4h9_signals.jsonl'
H4H9_OUTCOMES = ROOT / 'data' / 'h4h9_outcomes.jsonl'
H4H9_SUMMARY = ROOT / 'data' / 'h4h9_summary.json'
H4H10_SIGNALS = ROOT / 'data' / 'h4h10_signals.jsonl'
H4H10_OUTCOMES = ROOT / 'data' / 'h4h10_outcomes.jsonl'
H4H10_SUMMARY = ROOT / 'data' / 'h4h10_summary.json'
H4H11_SIGNALS = ROOT / 'data' / 'h4h11_signals.jsonl'
H4H11_OUTCOMES = ROOT / 'data' / 'h4h11_outcomes.jsonl'
H4H11_SUMMARY = ROOT / 'data' / 'h4h11_summary.json'
TIKTOK_SIGNALS = ROOT / 'data' / 'tiktok_ob_signals.jsonl'
TIKTOK_OUTCOMES = ROOT / 'data' / 'tiktok_ob_outcomes.jsonl'
TIKTOK_SUMMARY = ROOT / 'data' / 'tiktok_ob_summary.json'
VOLUME_SIGNALS = ROOT / 'data' / 'volume_confirm_or_signals.jsonl'
VOLUME_OUTCOMES = ROOT / 'data' / 'volume_confirm_or_outcomes.jsonl'
VOLUME_SUMMARY = ROOT / 'data' / 'volume_confirm_or_summary.json'
N6_SIGNALS = ROOT / 'data' / 'n6_turn_of_month_signals.jsonl'
N6_OUTCOMES = ROOT / 'data' / 'n6_turn_of_month_outcomes.jsonl'
N6_SUMMARY = ROOT / 'data' / 'n6_turn_of_month_summary.json'
HUNTER3_SIGNALS = ROOT / 'data' / 'hunter3_signals.jsonl'
HUNTER3_OUTCOMES = ROOT / 'data' / 'hunter3_outcomes.jsonl'
HUNTER3_SUMMARY = ROOT / 'data' / 'hunter3_summary.json'
HUNTER9_SIGNALS = ROOT / 'data' / 'hunter9_signals.jsonl'
HUNTER9_OUTCOMES = ROOT / 'data' / 'hunter9_outcomes.jsonl'
HUNTER9_SUMMARY = ROOT / 'data' / 'hunter9_summary.json'
C41_SIGNALS = ROOT / 'data' / 'c41_signals.jsonl'
C41_OUTCOMES = ROOT / 'data' / 'c41_outcomes.jsonl'
C41_SUMMARY = ROOT / 'data' / 'c41_summary.json'
T48_SIGNALS = ROOT / 'data' / 't48_sweep_fade_signals.jsonl'
T48_OUTCOMES = ROOT / 'data' / 't48_sweep_fade_outcomes.jsonl'
T48_SUMMARY = ROOT / 'data' / 't48_sweep_fade_summary.json'
T51_SIGNALS = ROOT / 'data' / 't51_four_fvg_signals.jsonl'
T51_OUTCOMES = ROOT / 'data' / 't51_four_fvg_outcomes.jsonl'
T51_SUMMARY = ROOT / 'data' / 't51_four_fvg_summary.json'
LIVE1_SIGNALS = ROOT / 'data' / 'live1_manual_signals.jsonl'
LIVE1_OUTCOMES = ROOT / 'data' / 'live1_manual_outcomes.jsonl'
LIVE1_SUMMARY = ROOT / 'data' / 'live1_manual_summary.json'

NY = 'America/New_York'

def now():
    return datetime.now(timezone.utc)

def append_jsonl(path, row):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a', encoding='utf-8') as f:
        f.write(json.dumps(row, ensure_ascii=False) + '\n')

def read_jsonl(path):
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding='utf-8').splitlines() if x.strip()]

def fetch_current():
    stamp = now().strftime('%Y%m%dT%H%M%SZ')
    outdir = RAW / stamp
    outdir.mkdir(parents=True, exist_ok=True)
    meta = {}
    s = requests.Session()
    s.headers['User-Agent'] = 'Mozilla/5.0 (research; delayed data)'
    for sym in rb.SYMBOLS:
        requested = now()
        url = f'https://query1.finance.yahoo.com/v8/finance/chart/{quote(sym, safe="")}?range=5d&interval=5m&includePrePost=false'
        try:
            r = s.get(url, timeout=30)
            received = now()
            name = sym.replace('^','').replace('=','_').replace('-','_') + '.json'
            (outdir / name).write_bytes(r.content)
            meta[sym] = {'source': 'Yahoo chart API delayed/research-only', 'url': url,
                         'requested_at': requested.isoformat(), 'received_at': received.isoformat(),
                         'status': r.status_code, 'bytes': len(r.content), 'file': str(outdir / name)}
            if r.status_code != 200:
                meta[sym]['error'] = 'http_status'
        except Exception as exc:
            meta[sym] = {'source': 'Yahoo chart API delayed/research-only', 'url': url,
                         'requested_at': requested.isoformat(), 'received_at': now().isoformat(),
                         'status': None, 'error': type(exc).__name__}
        time.sleep(0.35)
    (outdir / 'fetch_meta.json').write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    return outdir, meta

def load_from(directory, sym):
    path = directory / (sym.replace('^','').replace('=','_').replace('-','_') + '.json')
    raw = json.loads(path.read_text())
    res = raw['chart']['result'][0]
    q = res['indicators']['quote'][0]
    df = pd.DataFrame({'ts': pd.to_datetime(res['timestamp'], unit='s', utc=True),
                       'open': q['open'], 'high': q['high'], 'low': q['low'],
                       'close': q['close'], 'volume': q.get('volume')})
    df = df.dropna(subset=['open','high','low','close']).drop_duplicates('ts').set_index('ts').sort_index()
    df.index = df.index + pd.Timedelta(minutes=5)  # bar end
    return df

def build_features(bars):
    spx = bars['^GSPC'].copy()
    spx['ny'] = spx.index.tz_convert(NY)
    spx['date'] = spx['ny'].dt.date
    spx['mins'] = spx['ny'].dt.hour*60 + spx['ny'].dt.minute
    d = spx[(spx.mins >= 600) & (spx.mins <= 900)].copy()
    feats = pd.DataFrame(index=d.index)
    for sym in rb.CORE:
        c = bars[sym]['close'].reindex(d.index).ffill(limit=2)
        for k in [1,3,6,12]:
            feats[f'{sym}_ret{k*5}'] = np.log(c / c.shift(k))
    mega = []
    for sym in rb.MEGA:
        c = bars[sym]['close'].reindex(d.index).ffill(limit=2)
        mega.append(np.log(c / c.shift(3)))
    mega = pd.DataFrame(mega).T
    feats['breadth_mean15'] = mega.mean(axis=1)
    feats['breadth_frac_pos15'] = (mega > 0).mean(axis=1)
    rng = d['high'] - d['low']
    feats['range_ratio'] = rng / rng.shift(1).rolling(12).mean()
    r1 = np.log(d['close']/d['close'].shift(1))
    feats['ret_z'] = r1 / r1.shift(1).rolling(12).std()
    spy = bars['SPY'].reindex(d.index)
    tmp = pd.DataFrame({'date': d['date'], 'pv': spy['close']*spy['volume'], 'v': spy['volume'], 'c': spy['close']})
    vwap = tmp.groupby('date').apply(lambda x: x['pv'].cumsum()/x['v'].cumsum())
    if isinstance(vwap.index, pd.MultiIndex):
        vwap.index = vwap.index.get_level_values(1)
    feats['spy_vwap_dist'] = np.log(tmp['c'] / vwap.reindex(d.index))
    for sym in ['SPY','QQQ','ES=F','NQ=F']:
        v = bars[sym]['volume'].reindex(d.index).replace(0, np.nan)
        feats[f'{sym}_vol_z'] = np.log1p(v) - np.log1p(v.shift(1).rolling(12).median())
    feats['mins_since_open'] = (d['mins'] - 570) / 390
    out = feats.copy()
    out['date'] = d['date']
    out['entry'] = spx['open'].shift(-1).reindex(d.index)
    out['exit'] = spx['close'].shift(-7).reindex(d.index)
    exit_date = pd.Series(spx['date'].shift(-7).values, index=spx.index).reindex(d.index)
    out['exit_same_session'] = exit_date == d['date']
    return out.replace([np.inf,-np.inf], np.nan), list(feats.columns), spx

def frozen_model():
    df, cols = rb.build()
    df = df[df.date.astype(str) <= '2026-12-17']
    model = make_pipeline(StandardScaler(), LogisticRegression(C=0.1, class_weight='balanced', max_iter=1000))
    model.fit(df[cols], (df.y > 0).astype(int))
    p = model.predict_proba(df[cols])[:,1]
    threshold = float(np.quantile(np.maximum(p, 1-p), .80))
    return model, cols, threshold, str(df.date.min()), str(df.date.max()), len(df)

def summarize():
    decisions = [d for d in read_jsonl(DECISIONS) if d.get('selected')]
    outcomes = read_jsonl(OUTCOMES)
    by_id = {o['decision_id']: o for o in outcomes}
    matured = [by_id[d['decision_id']] for d in decisions if d['decision_id'] in by_id]
    result = {'status': 'NOT_READY', 'orders_enabled': False,
              'decisions_total': len(read_jsonl(DECISIONS)), 'selected': len(decisions),
              'matured': len(matured), 'sessions_selected': len({d['session_date'] for d in decisions})}
    if matured:
        gross = np.array([o['gross_points'] for o in matured], dtype=float)
        result.update({'accuracy': float(np.mean([o['correct'] for o in matured])),
                       'mean_net_1': float(np.mean(gross - 1.0)),
                       'mean_net_2': float(np.mean(gross - 2.0)),
                       'total_net_1': float(np.sum(gross - 1.0))})
        dates = sorted({o['session_date'] for o in matured})
        if len(dates) >= 2:
            groups = [np.array([o['gross_points']-1.0 for o in matured if o['session_date']==d]) for d in dates]
            rng = np.random.default_rng(18)
            boots = [np.concatenate([groups[i] for i in rng.integers(0,len(groups),len(groups))]).mean() for _ in range(5000)]
            result['bootstrap95_mean_net_1'] = [float(np.quantile(boots,.025)), float(np.quantile(boots,.975))]
    SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY.write_text(json.dumps(result, indent=2, ensure_ascii=False))
    return result

def run_h2h6(bars, received):
    """Frozen round-3 candidate on new sessions only; shadow, no orders."""
    cfg = h2h6.load_config()
    feats = h2h6.build_features(bars)
    valid = feats.dropna(subset=cfg['features'])
    valid = valid[(valid.mins >= 600) & (valid.mins <= 900)]
    signal = None
    if len(valid):
        ts = valid.index.max()
        scored = h2h6.score_row(valid.loc[ts], cfg)
        age = float((received - ts).total_seconds())
        session_date = str(valid.loc[ts, 'date'])
        eligible = bool(session_date > h2h6.TRAIN_THROUGH and age <= 1200)
        prior = read_jsonl(H2H6_SIGNALS)
        spaced = all(ts >= pd.Timestamp(p['decision_ts'])
                     + pd.Timedelta(minutes=30) for p in prior)
        if scored and eligible and scored['selected_raw'] and spaced:
            signal = {'signal_id': 'h2h6-' + ts.strftime('%Y%m%dT%H%M%SZ'),
                      'decision_ts': ts.isoformat(),
                      'session_date': session_date,
                      'received_at': received.isoformat(),
                      'quote_age_seconds': age,
                      'source': 'Yahoo chart API delayed/research-only',
                      'live': False, 'side': scored['side'],
                      'p_timing10': scored['p_timing10'],
                      'p_up': scored['p_up'], 'score': scored['score'],
                      'threshold': scored['threshold'],
                      'candidate': cfg['candidate'],
                      'train_through': cfg['train_through'],
                      'exit_rule': cfg['exit'], 'orders_enabled': False,
                      'readiness': 'NOT_READY'}
            if signal['signal_id'] not in {p['signal_id'] for p in prior}:
                append_jsonl(H2H6_SIGNALS, signal)
            else:
                signal['duplicate'] = True
    # Mature prior signals with the frozen adaptive exit.
    done = {o['signal_id'] for o in read_jsonl(H2H6_OUTCOMES)}
    for s in read_jsonl(H2H6_SIGNALS):
        if s['signal_id'] in done:
            continue
        outcome = h2h6.adaptive_outcome(
            bars['^GSPC'], pd.Timestamp(s['decision_ts']), s['side'])
        if outcome:
            append_jsonl(H2H6_OUTCOMES, {
                'signal_id': s['signal_id'],
                'session_date': s['session_date'], 'side': s['side'],
                **outcome, 'evaluated_at': now().isoformat(),
                'source': 'Yahoo chart API delayed/research-only',
                'orders_enabled': False})
    summary = h2h6.summarize(read_jsonl(H2H6_SIGNALS),
                             read_jsonl(H2H6_OUTCOMES))
    H2H6_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    H2H6_SUMMARY.write_text(json.dumps(summary, indent=2,
                                       ensure_ascii=False))
    return signal, summary


def run_h4h6(bars, received):
    """Frozen round-5 second candidate on new sessions only; shadow."""
    cfg = h4h6.load_config()
    feats = h4h6.build_features(bars)
    valid = feats.dropna(subset=cfg['features'])
    valid = valid[(valid.mins >= 600) & (valid.mins <= 900)]
    signal = None
    if len(valid):
        ts = valid.index.max()
        scored = h4h6.score_row(valid.loc[ts], cfg)
        age = float((received - ts).total_seconds())
        session_date = str(valid.loc[ts, 'date'])
        eligible = bool(session_date > h4h6.TRAIN_THROUGH and age <= 1200)
        prior = read_jsonl(H4H6_SIGNALS)
        spaced = all(ts >= pd.Timestamp(p['decision_ts'])
                     + pd.Timedelta(minutes=30) for p in prior)
        if scored and eligible and scored['selected_raw'] and spaced:
            signal = {'signal_id': 'h4h6-' + ts.strftime('%Y%m%dT%H%M%SZ'),
                      'decision_ts': ts.isoformat(),
                      'session_date': session_date,
                      'received_at': received.isoformat(),
                      'quote_age_seconds': age,
                      'source': 'Yahoo chart API delayed/research-only',
                      'live': False, 'side': scored['side'],
                      'p_timing30': scored['p_timing30'],
                      'p_up': scored['p_up'], 'score': scored['score'],
                      'threshold': scored['threshold'],
                      'candidate': cfg['candidate'],
                      'train_through': cfg['train_through'],
                      'exit_rule': cfg['exit'], 'orders_enabled': False,
                      'readiness': 'NOT_READY'}
            if signal['signal_id'] not in {p['signal_id'] for p in prior}:
                append_jsonl(H4H6_SIGNALS, signal)
            else:
                signal['duplicate'] = True
    done = {o['signal_id'] for o in read_jsonl(H4H6_OUTCOMES)}
    for s in read_jsonl(H4H6_SIGNALS):
        if s['signal_id'] in done:
            continue
        outcome = h4h6.adaptive_outcome(
            bars['^GSPC'], pd.Timestamp(s['decision_ts']), s['side'])
        if outcome:
            append_jsonl(H4H6_OUTCOMES, {
                'signal_id': s['signal_id'],
                'session_date': s['session_date'], 'side': s['side'],
                **outcome, 'evaluated_at': now().isoformat(),
                'source': 'Yahoo chart API delayed/research-only',
                'orders_enabled': False})
    summary = h4h6.summarize(read_jsonl(H4H6_SIGNALS),
                             read_jsonl(H4H6_OUTCOMES))
    H4H6_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    H4H6_SUMMARY.write_text(json.dumps(summary, indent=2,
                                       ensure_ascii=False))
    return signal, summary


def run_h4h7(bars, received):
    """Frozen round-5 third candidate (wider take) on new sessions only; shadow."""
    cfg = h4h7.load_config()
    feats = h4h7.build_features(bars)
    valid = feats.dropna(subset=cfg['features'])
    valid = valid[(valid.mins >= 600) & (valid.mins <= 900)]
    signal = None
    if len(valid):
        ts = valid.index.max()
        scored = h4h7.score_row(valid.loc[ts], cfg)
        age = float((received - ts).total_seconds())
        session_date = str(valid.loc[ts, 'date'])
        eligible = bool(session_date > h4h7.TRAIN_THROUGH and age <= 1200)
        prior = read_jsonl(H4H7_SIGNALS)
        spaced = all(ts >= pd.Timestamp(p['decision_ts'])
                     + pd.Timedelta(minutes=30) for p in prior)
        if scored and eligible and scored['selected_raw'] and spaced:
            signal = {'signal_id': 'h4h7-' + ts.strftime('%Y%m%dT%H%M%SZ'),
                      'decision_ts': ts.isoformat(),
                      'session_date': session_date,
                      'received_at': received.isoformat(),
                      'quote_age_seconds': age,
                      'source': 'Yahoo chart API delayed/research-only',
                      'live': False, 'side': scored['side'],
                      'p_timing30': scored['p_timing30'],
                      'p_up': scored['p_up'], 'score': scored['score'],
                      'threshold': scored['threshold'],
                      'candidate': cfg['candidate'],
                      'train_through': cfg['train_through'],
                      'exit_rule': cfg['exit'], 'orders_enabled': False,
                      'readiness': 'NOT_READY'}
            if signal['signal_id'] not in {p['signal_id'] for p in prior}:
                append_jsonl(H4H7_SIGNALS, signal)
            else:
                signal['duplicate'] = True
    done = {o['signal_id'] for o in read_jsonl(H4H7_OUTCOMES)}
    for s in read_jsonl(H4H7_SIGNALS):
        if s['signal_id'] in done:
            continue
        outcome = h4h7.adaptive_outcome(
            bars['^GSPC'], pd.Timestamp(s['decision_ts']), s['side'])
        if outcome:
            append_jsonl(H4H7_OUTCOMES, {
                'signal_id': s['signal_id'],
                'session_date': s['session_date'], 'side': s['side'],
                **outcome, 'evaluated_at': now().isoformat(),
                'source': 'Yahoo chart API delayed/research-only',
                'orders_enabled': False})
    summary = h4h7.summarize(read_jsonl(H4H7_SIGNALS),
                             read_jsonl(H4H7_OUTCOMES))
    H4H7_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    H4H7_SUMMARY.write_text(json.dumps(summary, indent=2,
                                       ensure_ascii=False))
    return signal, summary

def run_h4h9(bars, received):
    """Frozen round-5 fourth candidate (wider take/stop) on new sessions only; shadow."""
    cfg = h4h9.load_config()
    feats = h4h9.build_features(bars)
    valid = feats.dropna(subset=cfg['features'])
    valid = valid[(valid.mins >= 600) & (valid.mins <= 900)]
    signal = None
    if len(valid):
        ts = valid.index.max()
        scored = h4h9.score_row(valid.loc[ts], cfg)
        age = float((received - ts).total_seconds())
        session_date = str(valid.loc[ts, 'date'])
        eligible = bool(session_date > h4h9.TRAIN_THROUGH and age <= 1200)
        prior = read_jsonl(H4H9_SIGNALS)
        spaced = all(ts >= pd.Timestamp(p['decision_ts'])
                     + pd.Timedelta(minutes=30) for p in prior)
        if scored and eligible and scored['selected_raw'] and spaced:
            signal = {'signal_id': 'h4h9-' + ts.strftime('%Y%m%dT%H%M%SZ'),
                      'decision_ts': ts.isoformat(),
                      'session_date': session_date,
                      'received_at': received.isoformat(),
                      'quote_age_seconds': age,
                      'source': 'Yahoo chart API delayed/research-only',
                      'live': False, 'side': scored['side'],
                      'p_timing30': scored['p_timing30'],
                      'p_up': scored['p_up'], 'score': scored['score'],
                      'threshold': scored['threshold'],
                      'candidate': cfg['candidate'],
                      'train_through': cfg['train_through'],
                      'exit_rule': cfg['exit'], 'orders_enabled': False,
                      'readiness': 'NOT_READY'}
            if signal['signal_id'] not in {p['signal_id'] for p in prior}:
                append_jsonl(H4H9_SIGNALS, signal)
            else:
                signal['duplicate'] = True
    done = {o['signal_id'] for o in read_jsonl(H4H9_OUTCOMES)}
    for s in read_jsonl(H4H9_SIGNALS):
        if s['signal_id'] in done:
            continue
        outcome = h4h9.adaptive_outcome(
            bars['^GSPC'], pd.Timestamp(s['decision_ts']), s['side'])
        if outcome:
            append_jsonl(H4H9_OUTCOMES, {
                'signal_id': s['signal_id'],
                'session_date': s['session_date'], 'side': s['side'],
                **outcome, 'evaluated_at': now().isoformat(),
                'source': 'Yahoo chart API delayed/research-only',
                'orders_enabled': False})
    summary = h4h9.summarize(read_jsonl(H4H9_SIGNALS),
                             read_jsonl(H4H9_OUTCOMES))
    H4H9_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    H4H9_SUMMARY.write_text(json.dumps(summary, indent=2,
                                       ensure_ascii=False))
    return signal, summary

def run_h4h10(bars, received):
    """Round-8 H10: H4+H9, earliest decision 10:30 NY; forward shadow."""
    cfg = h4h10.load_config()
    feats = h4h10.build_features(bars)
    valid = feats.dropna(subset=cfg['features'])
    valid = valid[(valid.mins >= h4h10.MIN_MINS) & (valid.mins <= 900)]
    signal = None
    if len(valid):
        ts = valid.index.max()
        scored = h4h10.score_row(valid.loc[ts], cfg)
        age = float((received - ts).total_seconds())
        session_date = str(valid.loc[ts, 'date'])
        eligible = bool(session_date > h4h10.TRAIN_THROUGH and age <= 1200)
        prior = read_jsonl(H4H10_SIGNALS)
        spaced = all(ts >= pd.Timestamp(p['decision_ts'])
                     + pd.Timedelta(minutes=30) for p in prior)
        if scored and eligible and scored['selected_raw'] and spaced:
            signal = {'signal_id': 'h4h10-' + ts.strftime('%Y%m%dT%H%M%SZ'),
                      'decision_ts': ts.isoformat(),
                      'session_date': session_date,
                      'received_at': received.isoformat(),
                      'quote_age_seconds': age,
                      'source': 'Yahoo chart API delayed/research-only',
                      'live': False, 'side': scored['side'],
                      'p_timing30': scored['p_timing30'],
                      'p_up': scored['p_up'], 'score': scored['score'],
                      'threshold': scored['threshold'],
                      'candidate': cfg['candidate'],
                      'train_through': cfg['train_through'],
                      'exit_rule': cfg['exit'], 'orders_enabled': False,
                      'readiness': 'NOT_READY'}
            if signal['signal_id'] not in {p['signal_id'] for p in prior}:
                append_jsonl(H4H10_SIGNALS, signal)
            else:
                signal['duplicate'] = True
    done = {o['signal_id'] for o in read_jsonl(H4H10_OUTCOMES)}
    for s_ in read_jsonl(H4H10_SIGNALS):
        if s_['signal_id'] in done:
            continue
        outcome = h4h10.adaptive_outcome(
            bars['^GSPC'], pd.Timestamp(s_['decision_ts']), s_['side'])
        if outcome:
            append_jsonl(H4H10_OUTCOMES, {
                'signal_id': s_['signal_id'],
                'session_date': s_['session_date'], 'side': s_['side'],
                **outcome, 'evaluated_at': now().isoformat(),
                'source': 'Yahoo chart API delayed/research-only',
                'orders_enabled': False})
    summary = h4h10.summarize(read_jsonl(H4H10_SIGNALS),
                              read_jsonl(H4H10_OUTCOMES))
    H4H10_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    H4H10_SUMMARY.write_text(json.dumps(summary, indent=2,
                                        ensure_ascii=False))
    return signal, summary


def run_h4h11(bars, received):
    """Round-9 H11: H4+H9, 60m spacing; counts sessions after 2026-12-18."""
    cfg = h4h11.load_config()
    feats = h4h11.build_features(bars)
    valid = feats.dropna(subset=cfg['features'])
    valid = valid[(valid.mins >= 600) & (valid.mins <= 900)]
    signal = None
    if len(valid):
        ts = valid.index.max()
        scored = h4h11.score_row(valid.loc[ts], cfg)
        age = float((received - ts).total_seconds())
        session_date = str(valid.loc[ts, 'date'])
        eligible = bool(session_date > h4h11.COUNT_FROM_SESSION_AFTER and age <= 1200)
        prior = read_jsonl(H4H11_SIGNALS)
        spaced = all(ts >= pd.Timestamp(p['decision_ts'])
                     + pd.Timedelta(minutes=h4h11.SPACING_MINUTES) for p in prior)
        if scored and eligible and scored['selected_raw'] and spaced:
            signal = {'signal_id': 'h4h11-' + ts.strftime('%Y%m%dT%H%M%SZ'),
                      'decision_ts': ts.isoformat(),
                      'session_date': session_date,
                      'received_at': received.isoformat(),
                      'quote_age_seconds': age,
                      'source': 'Yahoo chart API delayed/research-only',
                      'live': False, 'side': scored['side'],
                      'p_timing30': scored['p_timing30'],
                      'p_up': scored['p_up'], 'score': scored['score'],
                      'threshold': scored['threshold'],
                      'candidate': cfg['candidate'],
                      'train_through': cfg['train_through'],
                      'exit_rule': cfg['exit'], 'orders_enabled': False,
                      'readiness': 'NOT_READY'}
            if signal['signal_id'] not in {p['signal_id'] for p in prior}:
                append_jsonl(H4H11_SIGNALS, signal)
            else:
                signal['duplicate'] = True
    done = {o['signal_id'] for o in read_jsonl(H4H11_OUTCOMES)}
    for s_ in read_jsonl(H4H11_SIGNALS):
        if s_['signal_id'] in done:
            continue
        outcome = h4h11.adaptive_outcome(
            bars['^GSPC'], pd.Timestamp(s_['decision_ts']), s_['side'])
        if outcome:
            append_jsonl(H4H11_OUTCOMES, {
                'signal_id': s_['signal_id'],
                'session_date': s_['session_date'], 'side': s_['side'],
                **outcome, 'evaluated_at': now().isoformat(),
                'source': 'Yahoo chart API delayed/research-only',
                'orders_enabled': False})
    summary = h4h11.summarize(read_jsonl(H4H11_SIGNALS),
                              read_jsonl(H4H11_OUTCOMES))
    H4H11_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    H4H11_SUMMARY.write_text(json.dumps(summary, indent=2,
                                        ensure_ascii=False))
    return signal, summary


def fetch_gspc_60d():
    """Longer ^GSPC 5m history so the frozen 1h EMA9 matches the
    historical test; delayed/research-only, never called live."""
    url = ('https://query1.finance.yahoo.com/v8/finance/chart/%5EGSPC'
           '?range=60d&interval=5m&includePrePost=false')
    r = requests.get(url, timeout=30,
                     headers={'User-Agent': 'Mozilla/5.0 (research; delayed data)'})
    r.raise_for_status()
    res = r.json()['chart']['result'][0]
    q = res['indicators']['quote'][0]
    df = pd.DataFrame({'ts': pd.to_datetime(res['timestamp'], unit='s', utc=True),
                       'open': q['open'], 'high': q['high'],
                       'low': q['low'], 'close': q['close']})
    df = df.dropna().drop_duplicates('ts').set_index('ts').sort_index()
    df.index = df.index + pd.Timedelta(minutes=5)  # bar end
    return df


def run_tiktok_ob(received):
    """Frozen TikTok order-block candidate; forward sessions only, shadow.

    Rules were frozen 2026-12-19 before any counted session, so scanning
    the whole fetched history and keeping only sessions after that date
    is forward measurement, not backfill tuning. Dedupe by signal_id.
    """
    spx = fetch_gspc_60d()
    prior = read_jsonl(TIKTOK_SIGNALS)
    known = {p['signal_id'] for p in prior}
    new_signals = []
    for sig in tiktok_ob.detect_signals(spx):
        if sig['session_date'] <= tiktok_ob.COUNT_FROM_SESSION_AFTER:
            continue
        if sig['signal_id'] in known:
            continue
        row = {**sig, 'received_at': received.isoformat(),
               'source': 'Yahoo chart API delayed/research-only',
               'live': False}
        append_jsonl(TIKTOK_SIGNALS, row)
        new_signals.append(row)
    done = {o['signal_id'] for o in read_jsonl(TIKTOK_OUTCOMES)}
    for sig in read_jsonl(TIKTOK_SIGNALS):
        if sig['signal_id'] in done:
            continue
        outcome = tiktok_ob.outcome(spx, sig)
        if outcome:
            append_jsonl(TIKTOK_OUTCOMES, {
                'signal_id': sig['signal_id'],
                'session_date': sig['session_date'], 'side': sig['side'],
                **outcome, 'evaluated_at': now().isoformat(),
                'source': 'Yahoo chart API delayed/research-only',
                'orders_enabled': False})
    summary = tiktok_ob.summarize(read_jsonl(TIKTOK_SIGNALS),
                                  read_jsonl(TIKTOK_OUTCOMES))
    TIKTOK_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    TIKTOK_SUMMARY.write_text(json.dumps(summary, indent=2,
                                         ensure_ascii=False))
    return new_signals, summary


def fetch_hourly(sym):
    """2y hourly bars (end-stamped) for the frozen VOLUME_CONFIRM_OR
    candidate; delayed/research-only, never called live. The 2y span
    matches the historical test so the 20-session SPY volume baseline
    and 10-session warmup behave identically."""
    url = ('https://query1.finance.yahoo.com/v8/finance/chart/'
           + quote(sym, safe='')
           + '?range=2y&interval=60m&includePrePost=false')
    r = requests.get(url, timeout=30,
                     headers={'User-Agent': 'Mozilla/5.0 (research; delayed data)'})
    r.raise_for_status()
    res = r.json()['chart']['result'][0]
    q = res['indicators']['quote'][0]
    df = pd.DataFrame({'ts': pd.to_datetime(res['timestamp'], unit='s', utc=True),
                       'open': q['open'], 'high': q['high'],
                       'low': q['low'], 'close': q['close'],
                       'volume': q.get('volume')})
    df = df.dropna(subset=['open', 'high', 'low', 'close']) \
        .drop_duplicates('ts').set_index('ts').sort_index()
    df.index = df.index + pd.Timedelta(minutes=60)  # bar end
    return df


def run_volume_confirm_or(received):
    """Frozen VOLUME_CONFIRM_OR candidate; forward sessions only, shadow.

    Rules frozen 2026-12-21 before any counted session (sessions after
    2026-12-21), so scanning the fetched history and keeping only
    later sessions is forward measurement, not backfill tuning. Only
    completed bars (bar end <= received) are used, so a partial hourly
    bar can neither create a signal nor mature an outcome. Dedupe by
    signal_id. No orders; NOT_READY.
    """
    spx = fetch_hourly('^GSPC')
    spy = fetch_hourly('SPY')
    spx = spx[spx.index <= received]
    spy = spy[spy.index <= received]
    prior = read_jsonl(VOLUME_SIGNALS)
    known = {p['signal_id'] for p in prior}
    new_signals = []
    for sig in volume_confirm_or.detect_signals(spx, spy):
        if sig['session_date'] <= volume_confirm_or.COUNT_FROM_SESSION_AFTER:
            continue
        if sig['signal_id'] in known:
            continue
        row = {**sig, 'received_at': received.isoformat(),
               'source': 'Yahoo chart API delayed/research-only',
               'live': False}
        append_jsonl(VOLUME_SIGNALS, row)
        new_signals.append(row)
    done = {o['signal_id'] for o in read_jsonl(VOLUME_OUTCOMES)}
    for sig in read_jsonl(VOLUME_SIGNALS):
        if sig['signal_id'] in done:
            continue
        outcome = volume_confirm_or.outcome(spx, sig)
        if outcome:
            append_jsonl(VOLUME_OUTCOMES, {
                'signal_id': sig['signal_id'],
                'session_date': sig['session_date'], 'side': sig['side'],
                **outcome, 'evaluated_at': now().isoformat(),
                'source': 'Yahoo chart API delayed/research-only',
                'orders_enabled': False})
    summary = volume_confirm_or.summarize(read_jsonl(VOLUME_SIGNALS),
                                          read_jsonl(VOLUME_OUTCOMES))
    VOLUME_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    VOLUME_SUMMARY.write_text(json.dumps(summary, indent=2,
                                         ensure_ascii=False))
    return new_signals, summary

def run_n6_turn_of_month(received):
    """Frozen N6 candidate; forward sessions only, shadow, no orders.

    Approved by Suhail 2026-12-23 as a forward-measurement exception
    (historical 60.0% below his 64% condition). Sessions after
    2026-12-23 only, count from zero, gate 50 mature trades with
    success >=60% @2, positive mean net and stability. Only completed
    bars (bar end <= received); a session outcome matures once its
    last bar is complete. NOT_READY.
    """
    spx = fetch_hourly('^GSPC')
    spx = spx[spx.index <= received]
    # drop today's incomplete session: keep sessions whose last bar
    # ended by 16:30 NY or that are before today (NY)
    today = pd.Timestamp(received).tz_convert(NY).date()
    sessions = n6_turn_of_month.daily_sessions(spx)
    complete = {d for d, _o, _c in sessions if d < today}
    if sessions and sessions[-1][0] == today:
        last_end = max(ts for ts in spx.index if ts.date() == today)
        if last_end.hour * 60 + last_end.minute >= 990:
            complete.add(today)
    spx = spx[[ts.date() in complete for ts in spx.index]]
    prior = read_jsonl(N6_SIGNALS)
    known = {p['signal_id'] for p in prior}
    new_signals = []
    for sig in n6_turn_of_month.detect_signals(spx):
        if sig['session_date'] <= n6_turn_of_month.COUNT_FROM_SESSION_AFTER:
            continue
        if sig['signal_id'] in known:
            continue
        row = {**sig, 'received_at': received.isoformat(),
               'source': 'Yahoo chart API delayed/research-only',
               'live': False}
        append_jsonl(N6_SIGNALS, row)
        new_signals.append(row)
    done = {o['signal_id'] for o in read_jsonl(N6_OUTCOMES)}
    for sig in read_jsonl(N6_SIGNALS):
        if sig['signal_id'] in done:
            continue
        outcome = n6_turn_of_month.outcome(spx, sig)
        if outcome:
            append_jsonl(N6_OUTCOMES, {
                'signal_id': sig['signal_id'],
                'session_date': sig['session_date'], 'side': sig['side'],
                **outcome, 'evaluated_at': now().isoformat(),
                'source': 'Yahoo chart API delayed/research-only',
                'orders_enabled': False})
    summary = n6_turn_of_month.summarize(read_jsonl(N6_SIGNALS),
                                         read_jsonl(N6_OUTCOMES))
    N6_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    N6_SUMMARY.write_text(json.dumps(summary, indent=2,
                                     ensure_ascii=False))
    return new_signals, summary


def fetch_vix_prior_close(session_dates):
    """Prior-session VIX daily close per session date (delayed/research)."""
    url = ('https://query1.finance.yahoo.com/v8/finance/chart/'
           + quote('^VIX', safe='')
           + '?range=2y&interval=1d&includePrePost=false')
    r = requests.get(url, timeout=30,
                     headers={'User-Agent': 'Mozilla/5.0 (research; delayed data)'})
    r.raise_for_status()  # 429: no retry, caller records the error
    res = r.json()['chart']['result'][0]
    q = res['indicators']['quote'][0]
    df = pd.DataFrame({'ts': pd.to_datetime(res['timestamp'], unit='s', utc=True),
                       'close': q['close']}).dropna()
    df['date'] = df['ts'].dt.tz_convert(NY).dt.date
    daily = df.drop_duplicates('date').set_index('date').sort_index()['close']
    return daily.reindex(pd.Index(session_dates)).shift(1)


def run_hunter3(received):
    """Frozen HUNTER3 candidate; forward sessions only, shadow, no orders.

    Historical 66.0% (101/153) net@2 on consumed data, selection-inflated,
    NOT proof. Sessions after 2026-12-23 only, count from zero, gate 50
    mature trades success >=64% @2 + positive mean + stability. Only
    completed bars (bar end <= received). NOT_READY.
    """
    spx = fetch_hourly('^GSPC')
    spx = spx[spx.index <= received]
    spy = fetch_hourly('SPY')
    spy = spy[spy.index <= received]
    confirmers = {}
    for sym in hunter3.CONFIRMERS:
        frame = fetch_hourly(sym)
        confirmers[sym] = frame[frame.index <= received]
    session_dates = sorted(hunter3.prepare(spx)['date'].unique())
    vix_prior = fetch_vix_prior_close(session_dates)
    prior = read_jsonl(HUNTER3_SIGNALS)
    known = {p['signal_id'] for p in prior}
    new_signals = []
    for sig in hunter3.detect_signals(spx, spy, confirmers, vix_prior):
        if sig['session_date'] <= hunter3.COUNT_FROM_SESSION_AFTER:
            continue
        if sig['signal_id'] in known:
            continue
        row = {**sig, 'received_at': received.isoformat(),
               'source': 'Yahoo chart API delayed/research-only',
               'live': False}
        append_jsonl(HUNTER3_SIGNALS, row)
        new_signals.append(row)
    done = {o['signal_id'] for o in read_jsonl(HUNTER3_OUTCOMES)}
    for sig in read_jsonl(HUNTER3_SIGNALS):
        if sig['signal_id'] in done:
            continue
        outcome = hunter3.outcome(spx, sig)
        if outcome:
            append_jsonl(HUNTER3_OUTCOMES, {
                'signal_id': sig['signal_id'],
                'session_date': sig['session_date'], 'side': sig['side'],
                **outcome, 'evaluated_at': now().isoformat(),
                'source': 'Yahoo chart API delayed/research-only',
                'orders_enabled': False})
    summary = hunter3.summarize(read_jsonl(HUNTER3_SIGNALS),
                                read_jsonl(HUNTER3_OUTCOMES))
    HUNTER3_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    HUNTER3_SUMMARY.write_text(json.dumps(summary, indent=2,
                                          ensure_ascii=False))
    return new_signals, summary



def run_hunter9(received):
    """Frozen HUNTER9 candidate; forward sessions only, shadow, no orders.

    Historical 71.6% (58/81) net@2 on consumed data, selection-inflated,
    NOT proof. Sessions after 2026-12-23 only, count from zero, gate 50
    mature trades success >=64% @2 + positive mean + stability. Only
    completed bars (bar end <= received). NOT_READY.
    """
    spx = fetch_hourly('^GSPC')
    spx = spx[spx.index <= received]
    spy = fetch_hourly('SPY')
    spy = spy[spy.index <= received]
    confirmers = {}
    for sym in hunter9.CONFIRMERS:
        frame = fetch_hourly(sym)
        confirmers[sym] = frame[frame.index <= received]
    session_dates = sorted(hunter9.prepare(spx)['date'].unique())
    vix_prior = fetch_vix_prior_close(session_dates)
    prior = read_jsonl(HUNTER9_SIGNALS)
    known = {p['signal_id'] for p in prior}
    new_signals = []
    for sig in hunter9.detect_signals(spx, spy, confirmers, vix_prior):
        if sig['session_date'] <= hunter9.COUNT_FROM_SESSION_AFTER:
            continue
        if sig['signal_id'] in known:
            continue
        row = {**sig, 'received_at': received.isoformat(),
               'source': 'Yahoo chart API delayed/research-only',
               'live': False}
        append_jsonl(HUNTER9_SIGNALS, row)
        new_signals.append(row)
    done = {o['signal_id'] for o in read_jsonl(HUNTER9_OUTCOMES)}
    for sig in read_jsonl(HUNTER9_SIGNALS):
        if sig['signal_id'] in done:
            continue
        outcome = hunter9.outcome(spx, sig)
        if outcome:
            append_jsonl(HUNTER9_OUTCOMES, {
                'signal_id': sig['signal_id'],
                'session_date': sig['session_date'], 'side': sig['side'],
                **outcome, 'evaluated_at': now().isoformat(),
                'source': 'Yahoo chart API delayed/research-only',
                'orders_enabled': False})
    summary = hunter9.summarize(read_jsonl(HUNTER9_SIGNALS),
                                read_jsonl(HUNTER9_OUTCOMES))
    HUNTER9_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    HUNTER9_SUMMARY.write_text(json.dumps(summary, indent=2,
                                          ensure_ascii=False))
    return new_signals, summary


def run_c41(received):
    """Frozen C4.1 composite candidate; forward sessions only, shadow, no orders.

    Historical 73.0% (65/89) net@2 +8.11 on consumed data, selection-inflated,
    NOT proof. Sessions after 2026-12-29 only, count from zero, gate 50
    mature trades success >=64% @2 + positive mean + stability. Only
    completed bars (bar end <= received). NOT_READY.
    """
    spx = fetch_hourly('^GSPC')
    spx = spx[spx.index <= received]
    spy = fetch_hourly('SPY')
    spy = spy[spy.index <= received]
    confirmers = {}
    for sym in c41.CONFIRMERS:
        frame = fetch_hourly(sym)
        confirmers[sym] = frame[frame.index <= received]
    session_dates = sorted(c41.prepare(spx)['date'].unique())
    vix_prior = fetch_vix_prior_close(session_dates)
    prior = read_jsonl(C41_SIGNALS)
    known = {p['signal_id'] for p in prior}
    new_signals = []
    for sig in c41.detect_signals(spx, spy, confirmers, vix_prior):
        if sig['session_date'] <= c41.COUNT_FROM_SESSION_AFTER:
            continue
        if sig['signal_id'] in known:
            continue
        row = {**sig, 'received_at': received.isoformat(),
               'source': 'Yahoo chart API delayed/research-only',
               'live': False}
        append_jsonl(C41_SIGNALS, row)
        new_signals.append(row)
    done = {o['signal_id'] for o in read_jsonl(C41_OUTCOMES)}
    for sig in read_jsonl(C41_SIGNALS):
        if sig['signal_id'] in done:
            continue
        outcome = c41.outcome(spx, sig)
        if outcome:
            append_jsonl(C41_OUTCOMES, {
                'signal_id': sig['signal_id'],
                'session_date': sig['session_date'], 'side': sig['side'],
                **outcome, 'evaluated_at': now().isoformat(),
                'source': 'Yahoo chart API delayed/research-only',
                'orders_enabled': False})
    summary = c41.summarize(read_jsonl(C41_SIGNALS),
                                read_jsonl(C41_OUTCOMES))
    C41_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    C41_SUMMARY.write_text(json.dumps(summary, indent=2,
                                          ensure_ascii=False))
    return new_signals, summary


def run_t48_sweep_fade(received):
    """Frozen T48 candidate; forward sessions only, shadow, no orders.

    Historical 53.6% (15/28) net@2 +9.39 on consumed data, below the
    64% gate, NOT proof. Sessions after 2026-12-23 only, count from
    zero, gate 50 mature trades success >=64% @2 + positive mean +
    stability. Only completed bars (bar end <= received). NOT_READY.
    """
    spx = fetch_gspc_60d()
    spx = spx[spx.index <= received]
    prior = read_jsonl(T48_SIGNALS)
    known = {p['signal_id'] for p in prior}
    new_signals = []
    for sig in t48_sweep_fade.detect_signals(spx):
        if sig['session_date'] <= t48_sweep_fade.COUNT_FROM_SESSION_AFTER:
            continue
        if sig['signal_id'] in known:
            continue
        row = {**sig, 'received_at': received.isoformat(),
               'source': 'Yahoo chart API delayed/research-only',
               'live': False}
        append_jsonl(T48_SIGNALS, row)
        new_signals.append(row)
    done = {o['signal_id'] for o in read_jsonl(T48_OUTCOMES)}
    for sig in read_jsonl(T48_SIGNALS):
        if sig['signal_id'] in done:
            continue
        outcome = t48_sweep_fade.outcome(spx, sig)
        if outcome:
            append_jsonl(T48_OUTCOMES, {
                'signal_id': sig['signal_id'],
                'session_date': sig['session_date'], 'side': sig['side'],
                **outcome, 'evaluated_at': now().isoformat(),
                'source': 'Yahoo chart API delayed/research-only',
                'orders_enabled': False})
    summary = t48_sweep_fade.summarize(read_jsonl(T48_SIGNALS),
                                       read_jsonl(T48_OUTCOMES))
    T48_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    T48_SUMMARY.write_text(json.dumps(summary, indent=2,
                                      ensure_ascii=False))
    return new_signals, summary


def run_t51_four_fvg(received):
    """Frozen T51 candidate; forward sessions only, shadow, no orders.

    Historical 80.0% (4/5) net@2 +25.25 on consumed data, sample
    near-nonexistent, NOT proof. Sessions after 2026-12-23 only, count
    from zero, gate 50 mature trades success >=64% @2 + positive mean
    + stability. Only completed bars (bar end <= received). NOT_READY.
    """
    spx = fetch_gspc_60d()
    spx = spx[spx.index <= received]
    prior = read_jsonl(T51_SIGNALS)
    known = {p['signal_id'] for p in prior}
    new_signals = []
    for sig in t51_four_fvg.detect_signals(spx):
        if sig['session_date'] <= t51_four_fvg.COUNT_FROM_SESSION_AFTER:
            continue
        if sig['signal_id'] in known:
            continue
        row = {**sig, 'received_at': received.isoformat(),
               'source': 'Yahoo chart API delayed/research-only',
               'live': False}
        append_jsonl(T51_SIGNALS, row)
        new_signals.append(row)
    done = {o['signal_id'] for o in read_jsonl(T51_OUTCOMES)}
    for sig in read_jsonl(T51_SIGNALS):
        if sig['signal_id'] in done:
            continue
        outcome = t51_four_fvg.outcome(spx, sig)
        if outcome:
            append_jsonl(T51_OUTCOMES, {
                'signal_id': sig['signal_id'],
                'session_date': sig['session_date'], 'side': sig['side'],
                **outcome, 'evaluated_at': now().isoformat(),
                'source': 'Yahoo chart API delayed/research-only',
                'orders_enabled': False})
    summary = t51_four_fvg.summarize(read_jsonl(T51_SIGNALS),
                                     read_jsonl(T51_OUTCOMES))
    T51_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    T51_SUMMARY.write_text(json.dumps(summary, indent=2,
                                      ensure_ascii=False))
    return new_signals, summary



def run_live1_manual(received):
    """LIVE1 manual method transferred to system; forward only, shadow.

    Historical 38.7% (77/199) net@2 -0.77 on consumed data: REJECT for
    the 64% gate, NOT proof. Alert every collector run (5 min in
    session) only on a clean opportunity, in Suhail's format inside
    wallet 172 USD, requesting his chain; no signal = no alert = no
    entry. Sessions after 2026-12-24 only, count from zero, gate 50
    mature trades success >=64% @2 + positive mean + stability.
    Only completed bars (bar end <= received). NOT_READY, no orders.
    Frozen candidates untouched.
    """
    spx = fetch_gspc_60d()
    spx = spx[spx.index <= received]
    prior = read_jsonl(LIVE1_SIGNALS)
    known = {p['signal_id'] for p in prior}
    new_signals = []
    for sig in live1_manual.detect_signals(spx):
        if sig['session_date'] <= live1_manual.COUNT_FROM_SESSION_AFTER:
            continue
        if sig['signal_id'] in known:
            continue
        age = float((received - pd.Timestamp(sig['decision_ts'])
                     ).total_seconds())
        row = {**sig, 'received_at': received.isoformat(),
               'spot_age_seconds': age,
               'alert_ar': live1_manual.alert_format(sig, age),
               'source': 'Yahoo ^GSPC chart API, spot age recorded',
               'live': age <= 120}
        append_jsonl(LIVE1_SIGNALS, row)
        new_signals.append(row)
    done = {o['signal_id'] for o in read_jsonl(LIVE1_OUTCOMES)}
    for sig in read_jsonl(LIVE1_SIGNALS):
        if sig['signal_id'] in done:
            continue
        outcome = live1_manual.outcome(spx, sig)
        if outcome:
            append_jsonl(LIVE1_OUTCOMES, {
                'signal_id': sig['signal_id'],
                'session_date': sig['session_date'], 'side': sig['side'],
                **outcome, 'evaluated_at': now().isoformat(),
                'source': 'Yahoo chart API delayed/research-only',
                'orders_enabled': False})
    summary = live1_manual.summarize(read_jsonl(LIVE1_SIGNALS),
                                     read_jsonl(LIVE1_OUTCOMES))
    LIVE1_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    LIVE1_SUMMARY.write_text(json.dumps(summary, indent=2,
                                        ensure_ascii=False))
    return new_signals, summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--session-only', action='store_true', help='skip outside Mon-Fri 09:55-15:45 New York')
    args = ap.parse_args()
    started = now()
    ny_now = pd.Timestamp(started).tz_convert(NY)
    if args.session_only and (ny_now.weekday() >= 5 or not (595 <= ny_now.hour*60+ny_now.minute <= 945)):
        print(json.dumps({'status':'skipped_outside_ny_session','ny_time':str(ny_now)}, ensure_ascii=False))
        return
    outdir, meta = fetch_current()
    bars = {}
    errors = {}
    for sym in rb.SYMBOLS:
        try:
            bars[sym] = load_from(outdir, sym)
        except Exception as exc:
            errors[sym] = type(exc).__name__
    run = {'run_started_at': started.isoformat(), 'run_finished_at': now().isoformat(),
           'ny_time': str(ny_now), 'raw_dir': str(outdir), 'source': 'Yahoo chart API delayed/research-only',
           'fetch_meta': meta, 'load_errors': errors,
           'spxw_bid_ask': {'status':'unavailable_no_lawful_source_currently',
                            'checked_at':'2026-12-18', 'cboe_status':403, 'yahoo_options_status':401,
                            'note':'No SPXW bid/ask recorded or invented.'},
           'orders_enabled': False, 'readiness':'NOT_READY'}
    decision = None
    if '^GSPC' in bars and len(bars) == len(rb.SYMBOLS):
        feats, cols, spx = build_features(bars)
        valid = feats.dropna(subset=cols)
        if len(valid):
            ts = valid.index.max()
            received = max(pd.Timestamp(m['received_at']) for m in meta.values() if m.get('received_at'))
            age = float((received - ts).total_seconds())
            model, train_cols, threshold, train_start, train_end, train_rows = frozen_model()
            assert cols == train_cols
            p = float(model.predict_proba(valid.loc[[ts], cols])[:,1][0])
            confidence = max(p, 1-p)
            side = 1 if p >= .5 else -1
            eligible_forward = bool(str(valid.loc[ts,'date']) > '2026-12-17' and age <= 1200)
            selected = bool(eligible_forward and confidence >= threshold)
            prior = [d for d in read_jsonl(DECISIONS) if d.get('selected')]
            if prior:
                last = pd.Timestamp(prior[-1]['decision_ts'])
                if ts < last + pd.Timedelta(minutes=30):
                    selected = False
            decision_id = ts.strftime('%Y%m%dT%H%M%SZ')
            decision = {'decision_id': decision_id, 'decision_ts': ts.isoformat(),
                        'session_date': str(valid.loc[ts,'date']), 'received_at': received.isoformat(),
                        'quote_age_seconds': age, 'source':'Yahoo chart API delayed/research-only',
                        'live': False, 'probability_up': p, 'confidence': confidence,
                        'threshold': threshold, 'side': side, 'selected': selected,
                        'eligible_forward': eligible_forward,
                        'model':'frozen_logistic_C0.1_train_through_2026-12-17',
                        'train_range':[train_start,train_end], 'train_rows':train_rows,
                        'spxw_bid_ask_status':'unavailable_no_lawful_source_currently',
                        'orders_enabled': False}
            existing = {d['decision_id'] for d in read_jsonl(DECISIONS)}
            if decision_id not in existing:
                append_jsonl(DECISIONS, decision)
            else:
                decision['duplicate'] = True
            # Mature prior decisions from current bars.
            outcome_ids = {o['decision_id'] for o in read_jsonl(OUTCOMES)}
            for d in read_jsonl(DECISIONS):
                if not d.get('selected') or d['decision_id'] in outcome_ids:
                    continue
                dts = pd.Timestamp(d['decision_ts'])
                if dts in feats.index and bool(feats.loc[dts,'exit_same_session']) and pd.notna(feats.loc[dts,'entry']) and pd.notna(feats.loc[dts,'exit']):
                    entry = float(feats.loc[dts,'entry']); exit_ = float(feats.loc[dts,'exit'])
                    gross = d['side'] * (exit_ - entry)
                    append_jsonl(OUTCOMES, {'decision_id':d['decision_id'],'session_date':d['session_date'],
                                            'entry':entry,'exit':exit_,'side':d['side'],
                                            'gross_points':float(gross),'net_1':float(gross-1),
                                            'correct':bool(np.sign(exit_-entry)==d['side']),
                                            'evaluated_at':now().isoformat(),
                                            'source':'Yahoo chart API delayed/research-only'})
            run['latest_bar_end'] = ts.isoformat()
            run['quote_age_seconds'] = age
            run['decision'] = decision
            h2h6_signal, h2h6_summary = run_h2h6(bars, received)
            run['h2h6_signal'] = h2h6_signal
            run['h2h6_summary'] = h2h6_summary
            h4h6_signal, h4h6_summary = run_h4h6(bars, received)
            run['h4h6_signal'] = h4h6_signal
            run['h4h6_summary'] = h4h6_summary
            h4h7_signal, h4h7_summary = run_h4h7(bars, received)
            run['h4h7_signal'] = h4h7_signal
            run['h4h7_summary'] = h4h7_summary
            h4h9_signal, h4h9_summary = run_h4h9(bars, received)
            run['h4h9_signal'] = h4h9_signal
            run['h4h9_summary'] = h4h9_summary
            h4h10_signal, h4h10_summary = run_h4h10(bars, received)
            run['h4h10_signal'] = h4h10_signal
            run['h4h10_summary'] = h4h10_summary
            h4h11_signal, h4h11_summary = run_h4h11(bars, received)
            run['h4h11_signal'] = h4h11_signal
            run['h4h11_summary'] = h4h11_summary
            try:
                tiktok_new, tiktok_summary = run_tiktok_ob(received)
                run['tiktok_ob_new_signals'] = tiktok_new
                run['tiktok_ob_summary'] = tiktok_summary
            except Exception as exc:  # never break the frozen candidates
                run['tiktok_ob_error'] = type(exc).__name__
            try:
                volume_new, volume_summary = run_volume_confirm_or(received)
                run['volume_confirm_or_new_signals'] = volume_new
                run['volume_confirm_or_summary'] = volume_summary
            except Exception as exc:  # never break the frozen candidates
                run['volume_confirm_or_error'] = type(exc).__name__
            try:
                n6_new, n6_summary = run_n6_turn_of_month(received)
                run['n6_turn_of_month_new_signals'] = n6_new
                run['n6_turn_of_month_summary'] = n6_summary
            except Exception as exc:  # never break the frozen candidates
                run['n6_turn_of_month_error'] = type(exc).__name__
            try:
                hunter3_new, hunter3_summary = run_hunter3(received)
                run['hunter3_new_signals'] = hunter3_new
                run['hunter3_summary'] = hunter3_summary
            except Exception as exc:  # never break the frozen candidates
                run['hunter3_error'] = type(exc).__name__
            try:
                hunter9_new, hunter9_summary = run_hunter9(received)
                run['hunter9_new_signals'] = hunter9_new
                run['hunter9_summary'] = hunter9_summary
            except Exception as exc:  # never break the frozen candidates
                run['hunter9_error'] = type(exc).__name__
            try:
                c41_new, c41_summary = run_c41(received)
                run['c41_new_signals'] = c41_new
                run['c41_summary'] = c41_summary
            except Exception as exc:  # never break the frozen candidates
                run['c41_error'] = type(exc).__name__
            try:
                t48_new, t48_summary = run_t48_sweep_fade(received)
                run['t48_sweep_fade_new_signals'] = t48_new
                run['t48_sweep_fade_summary'] = t48_summary
            except Exception as exc:  # never break the frozen candidates
                run['t48_sweep_fade_error'] = type(exc).__name__
            try:
                t51_new, t51_summary = run_t51_four_fvg(received)
                run['t51_four_fvg_new_signals'] = t51_new
                run['t51_four_fvg_summary'] = t51_summary
            except Exception as exc:  # never break the frozen candidates
                run['t51_four_fvg_error'] = type(exc).__name__
            try:
                live1_new, live1_summary = run_live1_manual(received)
                run['live1_manual_new_signals'] = live1_new
                run['live1_manual_summary'] = live1_summary
            except Exception as exc:  # never break the frozen candidates
                run['live1_manual_error'] = type(exc).__name__
    run['summary'] = summarize()
    append_jsonl(RUNS, run)
    print(json.dumps({'status':'ok','ny_time':str(ny_now),'raw_dir':str(outdir),
                      'latest_bar_end':run.get('latest_bar_end'),'quote_age_seconds':run.get('quote_age_seconds'),
                      'decision':decision,'summary':run['summary'],
                      'spxw_bid_ask':run['spxw_bid_ask'],'orders_enabled':False}, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()
