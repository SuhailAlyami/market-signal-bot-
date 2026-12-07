# QQQ -> SPX 1-minute lead-lag: too small to trade

Backlog item (ES/NQ lead-lag; tested with the Dukascopy QQQ and US500 1m CFDs, 2025 / 2026). The unmatched QQQ
move of the last minute barely predicts SPX: correlation +0.03 (2025) and +0.007 (2026) for the next minute, ~0 for
3-5 minutes. Trading the top/bottom 1% (thresholds from 2025) earns +0.15..+0.55 pts gross, below the 0.5 pt cost in
2026 (net -0.24..-0.35 pts, t down to -5). No usable lead. `python ll.py <dir with duka/>`.
