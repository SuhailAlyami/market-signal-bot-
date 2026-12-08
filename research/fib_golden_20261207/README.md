# Fibonacci golden zone (0.618-0.79) after a break of structure (owner video 2026-12-07): loses

Rule: after a BOS, buy the first bullish candle in the 0.618-0.79 retracement, stop under 0.79 (or at the swing low),
target the new high. 5m (as in the video) and 15m, SPX Dukascopy 2025 / 2026 + Yahoo Nov-Dec, 0.5 pt cost.
`python fib.py <dir with duka/ and sessions.json>`.
Result: 5m loses in both years (-0.06..-0.20R) despite a 47-60% win rate (the target is close, the stop is wide
after cost). 15m: +0.09..+0.14R in 2025 (n=42), -0.22R in 2026. No alert.

Second video (2026-12-08, qima_abd, same zone on 5m): added a limit entry at 0.705 (LIM705). 5m loses in both years
(stop under 0.79: -0.69R / -0.23R, win 10-15%; stop at the swing low: -0.18R / -0.01R). 15m with the swing-low stop
is ~0 in 2025 (+0.02R) and +0.39R in 2026 (t=1.9, n=56): one year only, not a candidate.
