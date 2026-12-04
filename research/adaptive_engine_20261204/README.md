# Adaptive condition engine (owner request 2026-12-04): NO combination survives out of sample

Decision times 10:30/11:30/12:30/13:30/14:30 NY, 461 sessions (Dukascopy US500 1m 2025-01..2026-11-10).
Conditions known at decision time: prior-day GEX tier, VIX1D, news day (jobs/FOMC), gap, move from open, last-30-min
move, realized/implied vol, position vs prior-day high/low and 30-min opening range, intraday range and position in it,
weekday, first/last day of month (numeric ones in train terciles). Combos: decision time x 1-2 conditions.
Actions: long/short underlying (0.5 pt cost) and buy ATM 0DTE call/put/straddle (BS with K=0.0367 from real IBKR
quotes, 0.3 pt per leg), exit at the close or after 60 min.
~15-23k combos per run; train t >= 2.5, n >= 15; test pass = t >= 2, n >= 8.
Result: 0 survivors in all four runs (2025->2026 and 2026->2025, underlying and options). Top train combos (t 3-3.5)
were negative in the test. Option buying combos rarely even reach t >= 2 in train (premium + costs).

## Explosion-day features (explosion_features.py)
Adding VIX1D/VIX term structure, jobs Friday and |gap| to GEX: test AUC 0.603 -> 0.630 (n=228, 34 events; not significant).
Practical split is better with GEX alone: 2026 top-20% risk days exploded 31%, bottom 20% 0% (all features: 22% / 7%).
Keep GEX as the morning explosion signal.
