# Early detection of intraday explosions: real but modest detection lift, not yet a profitable trade

Event: from a 5m close (10:00-15:00 NY), price runs K = 0.25% (~15-17 pts) in one direction within 30 min before
going K/2 against. Causal detectors at the bar close; Dukascopy US500 1m; 2025 / 2026 / Yahoo Nov-Dec.
`python xdet.py <dir with duka/, sessions.json, DIX.csv>`.

| detector | 2025 lift | 2026 lift | Nov-Dec lift | trade R 2025 / 2026 |
|---|---|---|---|---|
| BRK 60-min breakout | 1.17 | 1.09 | 1.05 | -0.04 / -0.05 |
| EXP breakout + bar range >= 2x | 1.60 (n=194) | 1.59 (n=166) | 1.45 | -0.07 / -0.09 |
| EXPL EXP on low-GEX days | 2.41 (n=66) | 1.92 (n=94) | 1.61 | +0.09 / -0.10 |
| CMP squeeze release | 0.62 | 0.37 | 0.00 | negative |

- Acceleration (EXP) is a stable explosion detector: the chance of a K-run in the break direction is ~1.6x the base
  rate in both years (z ~2.9 in 2025, ~2.3 in 2026), ~2x on low-GEX days. Squeeze-release breakouts are worse than
  random.
- It is still not a profitable underlying trade: precision 13-27% vs the 33% a 2:1 payoff needs; R < 0 after cost.
- Next (backlog): price the signal with real 0DTE option convexity (calibration K, VIX1D) and test whether buying
  the ATM option at EXP/EXPL signals beats its premium; and look for a direction filter that lifts precision.
No alert yet.
