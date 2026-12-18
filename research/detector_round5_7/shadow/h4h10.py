#!/usr/bin/env python3
"""Round-8 candidate H10: H4+H9 with earliest decision 10:30 NY only.

Single change vs frozen H4+H9 (h4h9.py): decision window starts at
mins>=630 instead of 600. Frozen 2026-12-18 before first eligible
forward collect, per detection_round8/PROTOCOL.md. Forward only,
shadow, NOT READY until n>=100 / >=40 new sessions and full gate.
"""
import json
from pathlib import Path

import h2h6
import h4h6
import h4h9

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / 'h4h10_frozen.json'
MIN_MINS = 630
TRAIN_THROUGH = h4h6.TRAIN_THROUGH


def load_config(path=CONFIG_PATH):
    return json.loads(Path(path).read_text(encoding='utf-8'))


build_features = h4h6.build_features
score_row = h4h6.score_row
adaptive_outcome = h4h9.adaptive_outcome


def summarize(signals, outcomes):
    result = h2h6.summarize(signals, outcomes)
    result['candidate'] = 'H4_microstructure+H10_from_1030NY_take_0.24pct_stop_0.15pct'
    return result
