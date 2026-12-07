# Opening-gap fill on high-GEX days: no edge

Backlog item. Fade the opening gap at the 09:35 close toward the prior close, stop at the same distance beyond, exit
12:00 or 15:55; filter on prior-day GEX rank. Dukascopy US500 1m 2025 / 2026 + Yahoo Nov-Dec, 0.5 pt cost.
`python gf.py <dir with duka/, sessions.json, DIX.csv>`.
Result: high-GEX days filled more often in 2025 (59%, +0.13R to noon, t=1.3) but reversed in 2026 (37%, -0.28R,
t=-2.1). All days ~0 (+0.04 / -0.07R). Low-GEX control negative. No alert.
