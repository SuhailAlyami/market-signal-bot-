# 0DTE ATM straddle at 10:30 NY, held to close, by prior-day GEX (research only, NOT READY)

Price model: straddle = K * SPX * VIX1D/100, K calibrated on ONE real IBKR quote (SPXW 2026-12-03 7375 C 15.7 + P 15.5 = 31.2
at 10:30, SPX 7376.5, VIX1D 12.05). 1 pt cost. Data: Yahoo ^GSPC/^VIX1D 1h (bar starting 09:30 closes 10:30), SqueezeMetrics GEX (previous session).

Result (results.txt): all days ~0. Prior-day GEX < 0: 2025 n=9 +44 (CI includes 0), 2026 n=11 +28 CI[+1,+55].
GEX high days: negative. Several subsets were inspected (multiple testing), calibration is a single point, so NOT proven.
Next: collect real 10:30 SPXW ATM straddle prices daily (IBKR) to test whether K differs on low-GEX / high-VIX1D days.

## 2026-12-04 follow-ups (negative / not proven)
- 10:30 momentum by GEX tier: no consistent effect.
- High-GEX last-30-min fade of the day's move: +2.4 pts (2025), +1.5 (2026), win 60%, but reversed in 2024 (Yahoo 1h); ~2 pts is below 0DTE option costs.
- Pin to round strikes (25/50/100) on high-GEX afternoons: none.
- Open-gap continuation 2011-26 looked strong from ^GSPC 09:30 "open", but that open is stale (unopened components); with a
  tradeable 09:35/09:40/10:00 entry the sign flips between 2025 (-) and 2026 (+): artifact, no edge.

## 2026-12-04 later
- Second real quote (calibration.csv): K 0.0383 (vs 0.0351). With it: buying the 10:30 straddle on high-GEX days loses
  (2026 -5.0 pts CI[-8.1,-1.8]); GEX<0 days +24 (2026, n=11) CI includes 0.
- Selling the mirror (short iron butterfly, wings 10-60 pts, BS wings with put-skew x1.3, 1 pt cost): no edge in any
  year after costs (ifly_results.txt). 0DTE premium at 10:30 looks roughly fairly priced; no free lunch either side.

- First-hour realized vol / VIX1D (q) as a straddle filter: no edge (2025 q>=1: +3.2 CI incl 0; 2026: -1.8). rv_iv_results.txt
