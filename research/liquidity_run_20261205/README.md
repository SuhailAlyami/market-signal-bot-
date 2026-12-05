# Liquidity run vs sweep (owner video 2026-12-05): no proven edge, one candidate frozen for the forward test

Video rule: after price closes beyond a liquidity level (prior high/low), the break is "real" (continuation) when
(1) the next candle holds above 50% of the break candle, (2) an FVG forms across the level, or (3) price retraces
into an FVG inside the leg (internal liquidity) and continues. Tested as continuation trades on SPX:
level = prior-day high/low (PDHL), 09:30-10:00 range (OR30) or 10-bar extreme (N10); entry BASE (break close, no
filter) / C50 / FVGL / INT; 5m / 15m; 1R / 2R; stop beyond the setup, 60-min exit, 0.5 pt cost, limit fills and exits
on 1m bars (stop in the fill minute = loss). Dukascopy US500 2025 (train) / 2026 (test) + Yahoo Nov-Dec 2026.
`python lrun.py <dir with duka/ and sessions.json>` -> results.txt.

Result (48 variants):
- positive in both years: 11 of 48 (about what chance gives); the best 2025 variant (N10 INT 5m 1R, t=1.9) is 0.00R
  in 2026, so selection on the training year fails.
- The video's filters do not beat the no-filter break baseline consistently; breaking the prior-day high/low and
  chasing it (BASE) loses in both years.
- One variant is positive in both years: PDHL FVGL 5m 1R (FVG spanning the prior-day high/low, limit at gap 50%):
  2025 n=26 +0.23R, 2026 n=33 +0.32R (after cost), combined n=59 +0.28R, t=2.3, avg +3.9 pts. With 48 variants tried
  this is not significant (multiple testing), and it trades only ~2-3 times a month.
Decision: no alert. PDHL FVGL 5m 1R is frozen as rule LRUN in `research/forward_shadow` (same PROMOTE/DROP verdict
at 30 forward trades); expect that to take about a year.
