# Previous daily candle zone + sweep + BOS + FVG (owner video 2026-12-06): no edge

Rule: after a green day buy in the zone between its open and low after a sweep, a break of structure and an FVG,
target the prior high (red day: mirror). SPX RTH, Dukascopy 2025 / 2026 + Yahoo Nov-Dec, 1m and 5m, 0.5 pt cost.
`python dcz.py <dir with duka/ and sessions.json>`.
Result: 0 of 9 variants positive in both years. The 2025 pick (1m BOS, target prior high: +0.27R) is -0.68R in 2026
(t=-4.2). Simply buying the prior open with the prior low as stop loses clearly in 2026 (-0.55R, t=-4.8). No alert.
