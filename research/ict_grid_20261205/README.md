# ICT concept grid (owner request 2026-12-05): no edge

240 variants of reversal-after-liquidity-sweep on SPX: swept level (5/10-bar extreme, prior-day high/low, 30-min
opening range) x entry (engulfing close, break of structure, FVG 50% limit, 50% of sweep bar limit) x 5m/15m x three
time windows x 1/2/3R targets; stop at the swept extreme, 60-min exit, 0.5 pt cost. Dukascopy 2025 / 2026 + Yahoo Nov-Dec.

First run showed dozens of "excellent" variants (50%-of-sweep-bar limit, t 4-9 in BOTH years). That was a bug: a fill
bar that also hit the stop was discarded as "sweep failed" instead of counted as a loss, and a target in the fill bar
was credited although the order inside the bar is unknown. Fixed (fill first, stop in the fill bar = loss, limit fills
and exits resolved on 1-minute bars). After the fix:
- variants positive in both years: 24 of 240 (60 expected by chance: the grid loses on average, -0.9 pts/trade)
- t >= 2 in both years: 0; best train variant (t=2.0) is negative in 2026, best 2026 variant is ~0 in 2025.
Conclusion: none of the ICT sweep/entry combinations has an edge on SPX intraday in 2025-26.
