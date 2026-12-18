#!/usr/bin/env python3
"""Frozen round-5 candidate 3: H4 microstructure + H7 wider take.

Identical signal model to frozen H4+H6 (h4h6.py); the single change is
the exit take-profit: +0.24% instead of +0.18% of decision close (stop
-0.12% and 30m time exit unchanged), per detection_round5/PROTOCOL.md
hypothesis H7. Frozen 2026-12-18 before that day's NY session; forward
count starts at zero on sessions after 2026-12-17. Shadow only: no
orders, NOT READY until n>=100 signals across >=40 new sessions and
the full round-2 gate passes on forward data.
"""
import json
from pathlib import Path

import numpy as np

import h2h6
import h4h6

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / 'h4h7_frozen.json'
TAKE = 0.0024
STOP = 0.0012
TRAIN_THROUGH = h4h6.TRAIN_THROUGH


def load_config(path=CONFIG_PATH):
    return json.loads(Path(path).read_text(encoding='utf-8'))


build_features = h4h6.build_features
score_row = h4h6.score_row


def adaptive_outcome(spx, decision_ts, side):
    """H7 exit; explosion event still defined at the 0.18% barrier."""
    if decision_ts not in spx.index:
        return None
    pos = spx.index.get_loc(decision_ts)
    if pos + 7 >= len(spx):
        return None
    window = spx.iloc[pos:pos + 8]
    ny_dates = window.index.tz_convert('America/New_York').date
    if len(set(ny_dates)) != 1:
        return None
    dec_close = float(window['close'].iloc[0])
    entry = float(window['open'].iloc[1])
    closes = window['close'].iloc[1:8].astype(float)
    ev_dir, ev_lead = 0, None
    for k, c in enumerate(closes.iloc[:6], start=1):
        rel = c / dec_close - 1
        if abs(rel) >= h2h6.BARRIER:
            ev_dir, ev_lead = int(np.sign(rel)), 5 * k
            break
    exit_price, exit_reason, exit_k = float(closes.iloc[6]), 'time_30m', 7
    for k, c in enumerate(closes, start=1):
        fav = side * (c - entry)
        if fav >= TAKE * dec_close:
            exit_price, exit_reason, exit_k = float(c), 'take_0.24pct', k
            break
        if fav <= -STOP * dec_close:
            exit_price, exit_reason, exit_k = float(c), 'stop_0.12pct', k
            break
    gross = side * (exit_price - entry)
    return {'entry': entry, 'exit': exit_price, 'exit_reason': exit_reason,
            'exit_after_minutes': 5 * exit_k, 'gross_points': float(gross),
            'net_1': float(gross - 1.0), 'net_2': float(gross - 2.0),
            'event_dir': ev_dir, 'event_lead_minutes': ev_lead,
            'true_detection': bool(ev_dir == side),
            'direction_correct': bool(np.sign(closes.iloc[6] - entry) == side)}


def summarize(signals, outcomes):
    result = h2h6.summarize(signals, outcomes)
    result['candidate'] = 'H4_microstructure+H7_take_0.24pct'
    return result
