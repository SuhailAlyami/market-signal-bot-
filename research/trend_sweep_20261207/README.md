# Trend + rejected sweep ("daily market algorithm", owner video 2026-12-07): no edge

Rule: in an up-trend buy the rejected sweep of a swing low (close back above the 10-bar low), stop at the sweep,
2R; mirror in a down-trend. Trend = 09:30 open / prior-day close / 60-min change; 5m and 15m; SPX Dukascopy 2025 /
2026 + Yahoo Nov-Dec, 0.5 pt cost. `python ts.py <dir with duka/ and sessions.json>`.
Result: no trend variant is positive in both years; most lose (5m prior-close filter -0.34R in 2025, t=-3.9). The
2025 pick (15m, 60-min trend, +0.05R, n=37) is -0.14R in 2026. The trend filter does not rescue sweep reversals
(see also research/ict_grid_20261205). No alert.
