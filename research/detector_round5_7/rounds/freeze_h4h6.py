#!/usr/bin/env python3
"""Freeze H4+H6 coefficients/threshold once, per PROTOCOL.md (round 5).

Fit on the 49 cached sessions through 2026-12-17, same row set as
rounds 2/4. Also verifies shadow feature parity (max abs diff 0.0).
Writes shadow/h4h6_frozen.json. Run once; do not refit during forward
shadow.
"""
import json, sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
REVIEW = ROOT.parent
sys.path.insert(0, str(REVIEW / 'detection_fix'))
sys.path.insert(0, str(REVIEW / 'detection_round2'))
sys.path.insert(0, str(REVIEW / 'shadow'))
import run_detection_fix as base  # noqa: E402
import run_round2 as r2  # noqa: E402
import h4h6  # noqa: E402


def model_cfg(pipe):
    scaler = pipe.named_steps['standardscaler']
    lr = pipe.named_steps['logisticregression']
    return {'scaler_mean': [float(v) for v in scaler.mean_],
            'scaler_scale': [float(v) for v in scaler.scale_],
            'coef': [float(v) for v in lr.coef_[0]],
            'intercept': float(lr.intercept_[0])}


def main():
    df, cols = base.build()
    x = r2.extra_features(df)
    for c in x.columns:
        df[c] = x[c]
    micro = list(x.columns)
    assert micro == h4h6.MICRO
    df['int_vol_accel'] = df['vol_regime'] * df['accel_^GSPC']
    df['int_vix_breadth'] = df['vix_term'] * df['breadth_mean15']
    df['int_comp_leadlag'] = df['range_compression'] * df['leadlag_nq_es_15']
    df['int_vol_frac'] = df['vol_regime'] * df['breadth_frac15']
    df['int_vix1d_accel_es'] = df['vix1d_chg15'] * df['accel_ES=F']
    inter = ['int_vol_accel', 'int_vix_breadth', 'int_comp_leadlag',
             'int_vol_frac', 'int_vix1d_accel_es']
    df = df.dropna(subset=micro + inter).copy()
    assert str(df.date.max()) == '2026-12-17', df.date.max()
    features = cols + micro

    m_t, m_d = r2.model(), r2.model()
    m_t.fit(df[features], (df.ev_dir != 0).astype(int))
    m_d.fit(df[features], (df.y_dir > 0).astype(int))
    pt = m_t.predict_proba(df[features])[:, 1]
    pu = m_d.predict_proba(df[features])[:, 1]
    scores = pt * np.abs(2 * pu - 1)
    threshold = float(np.quantile(scores, 0.90))

    cfg = {'candidate': 'H4_microstructure+H6_adaptive_exit',
           'frozen_on': '2026-12-18',
           'train_through': '2026-12-17',
           'train_sessions': int(df.date.nunique()),
           'train_rows': int(len(df)),
           'features': features,
           'threshold': threshold,
           'threshold_quantile': 0.9,
           'timing_model': model_cfg(m_t),
           'direction_model': model_cfg(m_d),
           'exit': {'take_pct': 0.0018, 'stop_pct': 0.0012,
                    'time_minutes': 30},
           'spacing_minutes': 30,
           'decision_window_ny': [600, 900],
           'gate': {'min_signals': 100, 'min_sessions': 40},
           'status': 'NOT_READY',
           'orders_enabled': False}
    out = REVIEW / 'shadow' / 'h4h6_frozen.json'
    out.write_text(json.dumps(cfg, indent=2, ensure_ascii=False))

    # Parity: shadow builder on cached bars vs training features.
    bars = {s: base.load(s) for s in base.SYMBOLS}
    shadow_feats = h4h6.build_features(bars).reindex(df.index)
    diff = (shadow_feats[features] - df[features]).abs()
    max_diff = float(diff.max().max())
    print(json.dumps({'written': str(out), 'threshold': threshold,
                      'train_rows': len(df),
                      'train_sessions': int(df.date.nunique()),
                      'features': len(features),
                      'parity_max_abs_diff': max_diff}, indent=2))
    assert max_diff == 0.0, max_diff


if __name__ == '__main__':
    main()
