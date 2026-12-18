#!/usr/bin/env python3
"""Frozen round-6 hypothesis H8. See PROTOCOL.md (written first).

One part changed vs round-4 A (H4+H6): take-profit +0.18% -> +0.24%.
Signal selection identical; only the exit gross differs. Consumed
period: even a gate pass earns only a future forward-shadow decision.
"""
import json, sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / 'detection_round2'))
sys.path.insert(0, str(ROOT.parent / 'detection_fix'))
import run_round2 as r2  # noqa: E402
import run_detection_fix as base  # noqa: E402

TAKE_H7 = 0.0024
THRESHOLD_Q = 0.925
STOP = 0.0012


def adaptive_gross_take(df, take):
    spx = base.load('^GSPC')
    dec_close = spx['close'].reindex(df.index)
    closes = pd.DataFrame({k: spx['close'].shift(-k).reindex(df.index)
                           for k in range(1, 8)})
    out = {}
    for side, name in [(1, 'gross_up'), (-1, 'gross_down')]:
        gross = side * (df['exit'] - df['entry'])
        done = pd.Series(False, index=df.index)
        for k in range(1, 8):
            fav = side * (closes[k] - df['entry'])
            hit = (~done) & ((fav >= take * dec_close)
                             | (fav <= -STOP * dec_close))
            gross = gross.where(~hit, fav)
            done = done | hit
        out[name] = gross
    return out['gross_up'], out['gross_down']


def main():
    df, cols = base.build()
    x = r2.extra_features(df)
    for c in x.columns:
        df[c] = x[c]
    micro = list(x.columns)
    df['int_vol_accel'] = df['vol_regime'] * df['accel_^GSPC']
    df['int_vix_breadth'] = df['vix_term'] * df['breadth_mean15']
    df['int_comp_leadlag'] = df['range_compression'] * df['leadlag_nq_es_15']
    df['int_vol_frac'] = df['vol_regime'] * df['breadth_frac15']
    df['int_vix1d_accel_es'] = df['vix1d_chg15'] * df['accel_ES=F']
    inter = ['int_vol_accel', 'int_vix_breadth', 'int_comp_leadlag',
             'int_vol_frac', 'int_vix1d_accel_es']
    df['gross_up'], df['gross_down'] = r2.adaptive_gross(df)
    df['h7_up'], df['h7_down'] = adaptive_gross_take(df, TAKE_H7)
    df = df.dropna(subset=micro + inter).copy()

    dates = sorted(df.date.unique())
    pred = pd.Series(0, index=df.index, dtype=float)
    fold_info = []
    lbl30 = lambda d: (d.ev_dir != 0).astype(int)  # noqa: E731
    for start in range(25, len(dates), 5):
        test_dates = dates[start:start + 5]
        train_dates = dates[:start]
        train = df[df.date.isin(train_dates)].copy()
        last_day = train_dates[-1]
        cutoff = train[train.date == last_day].index.max() - pd.Timedelta(minutes=30)
        train = train[~((train.date == last_day) & (train.index > cutoff))]
        test = df[df.date.isin(test_dates)]
        side, thr = r2.side_from(
            r2.fit_score(train, test, cols + micro, lbl30), train, test, q=THRESHOLD_Q)
        pred.loc[test.index] = side
        fold_info.append({'test_dates': [str(d) for d in test_dates],
                          'train_sessions': len(train_dates),
                          'threshold': thr})

    test_all = df[df.date.isin(dates[25:])]
    n_sess = len(dates[25:])
    n_ep = base.episodes(test_all)
    mom_s = base.summarize(base.select(test_all, np.sign(test_all.mom15)),
                           'momentum15', n_sess, n_ep)
    rng_rule = pd.Series(np.where(test_all.range_ratio >= 1.5,
                                  np.sign(test_all.mom15), 0),
                         index=test_all.index)
    rng_s = base.summarize(base.select(test_all, rng_rule),
                           'range_expansion', n_sess, n_ep)

    results = {}
    for name, up, dn in [('A_H4_H6_recheck', test_all.gross_up,
                          test_all.gross_down),
                         ('H8_q92.5_take_0.24pct', test_all.h7_up,
                          test_all.h7_down)]:
        # select_custom reads gross_up/gross_down columns, so swap them in.
        frame = test_all.copy()
        frame['gross_up'], frame['gross_down'] = up, dn
        tr = r2.select_custom(frame, pred.loc[test_all.index], up, dn)
        s = base.summarize(tr, name, n_sess, n_ep)
        fold_means, fold_n = [], []
        for fo in fold_info:
            sub = tr[tr.date.isin(fo['test_dates'])] if not tr.empty else tr
            fold_means.append(float((sub.gross - 1).mean())
                              if len(sub) else None)
            fold_n.append(int(len(sub)))
        s['fold_mean_net_1'] = fold_means
        s['fold_n'] = fold_n
        s['positive_folds'] = int(sum(
            1 for v in fold_means if v is not None and v > 0))
        gate = {
            'n>=50': s.get('n', 0) >= 50,
            'precision>=35%': s.get('precision', 0) >= .35,
            'precision>baselines': s.get('precision', 0)
                > mom_s.get('precision', 1)
                and s.get('precision', 0) > rng_s.get('precision', 1),
            'recall>=15%': (s.get('recall') or 0) >= .15,
            'median_lead>=10': (s.get('median_lead_true') or 0) >= 10,
            'false<=2/session': s.get('false_per_session', 99) <= 2.0,
            'mean_net_1>0': s.get('mean_net_1', -1) > 0,
            'mean_net_2>0': s.get('mean_net_2', -1) > 0,
            'bootstrap_lower>0': s.get('bootstrap95_mean_net_1', [-1])[0] > 0,
            'positive_folds>=60%': float(np.mean(
                [v is not None and v > 0 for v in fold_means])) >= .6,
            'session_concentration<=50%':
                (s.get('largest_positive_session_share') or 1) <= .5}
        gate = {k: bool(v) for k, v in gate.items()}
        gate['pass'] = bool(all(gate.values()))
        s['gate'] = gate
        results[name] = s
        tr.to_csv(ROOT / f'{name}_signals.csv', index=False)

    res = {'round': 6, 'hypothesis': 'H8 threshold q92.5 (one change vs H7)',
           'consumed_period': True,
           'sessions_total': len(dates),
           'date_range': [str(dates[0]), str(dates[-1])],
           'test_sessions': n_sess,
           'test_date_range': [str(dates[25]), str(dates[-1])],
           'explosion_episodes_test': n_ep,
           'folds': fold_info,
           'momentum_baseline': mom_s, 'range_baseline': rng_s,
           'results': results}
    (ROOT / 'result.json').write_text(
        json.dumps(res, indent=2, ensure_ascii=False))
    for name, s in results.items():
        print(name, json.dumps({k: s.get(k) for k in
              ['n', 'sessions', 'precision', 'recall', 'f1',
               'false_per_session', 'median_lead_true',
               'direction_accuracy', 'mean_net_1', 'total_net_1',
               'mean_net_2', 'total_net_2', 'bootstrap95_mean_net_1',
               'largest_positive_session_share', 'fold_mean_net_1',
               'fold_n', 'positive_folds']}, ensure_ascii=False),
              'GATE', s['gate']['pass'],
              [k for k, v in s['gate'].items() if not v and k != 'pass'])
    print('baselines mom prec', mom_s['precision'],
          'range prec', rng_s['precision'], 'episodes', n_ep)


if __name__ == '__main__':
    main()
