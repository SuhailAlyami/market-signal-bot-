# EMA 50/150 + pullback + stochastic cross scalp ("99.3% win rate", owner video 2026-12-07): loses

Rule: trend by EMA50 vs EMA150, pullback to the EMA50, stochastic cross out of oversold / overbought, stop under the
10-bar swing, target 1.5R. 1m / 5m, stochastic length 5 / 14, SPX Dukascopy 2025 / 2026 + Yahoo Nov-Dec, 0.5 pt cost.
`python es.py <dir with duka/ and sessions.json>`.
Result: win rate 36-48%, not 99%. 1m loses clearly in both years (-0.20..-0.27R per trade, t down to -11.6 over
2,000+ trades a year); 5m loses in 2025 (-0.17..-0.22R) and is ~0 in 2026. No alert.
