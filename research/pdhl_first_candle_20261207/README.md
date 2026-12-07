# Prior-day high/low + first reversal candle break (owner video 2026-12-07): no edge

Rule: buy at yesterday's low (sell at yesterday's high) after the first green (red) 15m candle, on the break of its
high (low), stop under the low since the touch. 15m and 5m, targets 2R / 3R / prior-day midpoint; SPX Dukascopy
2025 / 2026 + Yahoo Nov-Dec, 0.5 pt cost, stop orders filled on 1m. `python pfc.py <dir with duka/ and sessions.json>`.
Result: every variant is ~0 in 2025 (-0.03..+0.05R) and 0 or negative in 2026 (-0.14..-0.01R), n ~200 a year.
The 2025 pick (5m, 2R: +0.05R) is -0.01R in 2026. No alert.
