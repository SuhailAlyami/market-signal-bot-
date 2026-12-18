#!/usr/bin/env python3
"""Frozen round-5 candidate: H4 microstructure + H6 adaptive exit.

Second parallel forward-shadow candidate, frozen 2026-12-18 before the
2026-12-18 NY session and before any new-session data, per
detection_round5/PROTOCOL.md. Round-4 numbers for this combination were
post-hoc on a consumed period; this module earns nothing from them.
Coefficients/threshold in h4h6_frozen.json were fit once on sessions
through 2026-12-17 and must not be refit or retuned during forward
shadow. The frozen H2+H6 candidate (h2h6.py) is untouched. Shadow only:
no orders, NOT READY until n>=100 signals across >=40 new sessions and
the full round-2 gate passes on forward data.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import h2h6

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / 'h4h6_frozen.json'
MICRO = ['clv', 'wick_up', 'wick_dn', 'log_range', 'parkinson6',
         'amihud', 'signed_vol_proxy', 'ret_vol_corr6', 'range_pos12',
         'gap']
TRAIN_THROUGH = h2h6.TRAIN_THROUGH
MIN_SIGNALS = h2h6.MIN_SIGNALS
MIN_SESSIONS = h2h6.MIN_SESSIONS


def load_config(path=CONFIG_PATH):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def micro_features(bars):
    """Round-2 H4 microstructure proxies, same definitions as training."""
    spx = bars['^GSPC']
    spy = bars['SPY']
    idx = spx.index
    h, l, c, o = spx['high'], spx['low'], spx['close'], spx['open']
    rng = (h - l).replace(0, np.nan)
    x = pd.DataFrame(index=idx)
    x['clv'] = (2 * c - h - l) / rng
    x['wick_up'] = (h - np.maximum(o, c)) / rng
    x['wick_dn'] = (np.minimum(o, c) - l) / rng
    x['log_range'] = np.log(rng / c)
    x['parkinson6'] = np.sqrt((np.log(h / l) ** 2).rolling(6).mean()
                              / (4 * np.log(2)))
    vol = spy['volume'].reindex(idx).replace(0, np.nan)
    r1 = np.log(c / c.shift(1))
    x['amihud'] = r1.abs() / np.log1p(vol)
    vol_z = np.log1p(vol) - np.log1p(vol.shift(1).rolling(12).median())
    x['signed_vol_proxy'] = x['clv'] * vol_z
    x['ret_vol_corr6'] = r1.rolling(6).corr(np.log1p(vol).diff())
    hi12, lo12 = h.rolling(12).max(), l.rolling(12).min()
    x['range_pos12'] = (c - lo12) / (hi12 - lo12).replace(0, np.nan)
    x['gap'] = np.log(o / c.shift(1))
    return x.replace([np.inf, -np.inf], np.nan)


def build_features(bars):
    """Base features (h2h6 builder, frozen definitions) + microstructure."""
    f = h2h6.build_features(bars)
    micro = micro_features(bars).reindex(f.index)
    for c in MICRO:
        f[c] = micro[c]
    return f


def score_row(row, cfg):
    """H4 score = P(onset<=30m) * |2P(up)-1|; side from direction model."""
    features = cfg['features']
    if row[features].isna().any():
        return None
    p_timing = h2h6._prob(cfg['timing_model'], row, features)
    p_up = h2h6._prob(cfg['direction_model'], row, features)
    score = p_timing * abs(2 * p_up - 1)
    return {'p_timing30': float(p_timing), 'p_up': float(p_up),
            'score': float(score), 'threshold': cfg['threshold'],
            'side': 1 if p_up >= 0.5 else -1,
            'selected_raw': bool(score >= cfg['threshold'])}


# H6 adaptive exit and forward-gate summary are shared frozen logic.
adaptive_outcome = h2h6.adaptive_outcome


def summarize(signals, outcomes):
    result = h2h6.summarize(signals, outcomes)
    result['candidate'] = 'H4_microstructure+H6_adaptive_exit'
    return result
