#!/usr/bin/env python3
"""Round-9 candidate H11: H4+H9 with 60-minute signal spacing only.

Single change vs frozen H4+H9 (h4h9.py): spacing 30 -> 60 minutes.
Frozen 2026-12-18 during that NY session, so counting starts only on
sessions after 2026-12-18 (see detection_round9/PROTOCOL.md).
Forward only, shadow, NOT READY until n>=100 / >=40 new sessions and
the full gate passes.
"""
import json
from pathlib import Path

import h2h6
import h4h6
import h4h9

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / 'h4h11_frozen.json'
SPACING_MINUTES = 60
COUNT_FROM_SESSION_AFTER = '2026-12-18'
TRAIN_THROUGH = h4h6.TRAIN_THROUGH


def load_config(path=CONFIG_PATH):
    return json.loads(Path(path).read_text(encoding='utf-8'))


build_features = h4h6.build_features
score_row = h4h6.score_row
adaptive_outcome = h4h9.adaptive_outcome


def summarize(signals, outcomes):
    result = h2h6.summarize(signals, outcomes)
    result['candidate'] = 'H4_microstructure+H11_spacing60_take_0.24pct_stop_0.15pct'
    return result
