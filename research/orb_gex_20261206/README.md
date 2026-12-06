# Opening-range breakout on low-GEX days: no edge

Backlog item. OR 09:30-10:00; first 5m close beyond it 10:00-12:00, stop at the OR midpoint, target 2R or hold to
15:55; filter on prior-day GEX rank (all / < 1/3 / < 1/2). Dukascopy US500 1m 2025 / 2026 + Yahoo Nov-Dec, 0.5 pt cost.
`python orb.py <dir with duka/, sessions.json, DIX.csv>`.
Result: the 2025 pick (all days, hold to close: +0.09R, t=0.9) is -0.01R in 2026. Low-GEX days, where big moves are
more likely, are worse, not better (2025 -0.17..-0.26R; 2026 ~0): bigger days do not make the first break the right
direction. No alert.
