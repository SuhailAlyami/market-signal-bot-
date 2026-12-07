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

## Option pricing and direction filters (same day)
`xopt.py`: modelled 0DTE ATM option bought at the signal (Bachelier, VIX1D open, real calibration K=0.037, 0.3 pt per
side, no IV change). EXP alone: +2.9 pts at 30 min in 2025, -0.2 in 2026; EXPL: +8.3 -> +0.2. Not enough.
`xdir.py`: pre-registered direction filters. Only one helps in both years:
- VIX: the VIX 5m bar moves against the break (falls on an up-break). Event lift 1.99 (2025) / 2.14 (2026);
  modelled option P&L at 30 min +4.44 pts (t=2.1, n=138) / +0.37 pts (t=0.5, n=112). Robust to K 0.2-0.3% and 20-45
  min horizons (option P&L positive in both years in all four). QQQ and day-trend filters ~= EXP; prior-day close
  location hurts.
Decision: EXPVIX is a candidate, not proven (2026 small, modelled prices). Frozen as rule EXPVIX in
research/forward_shadow (forward data: Yahoo ^VIX / ^VIX1D 1m now collected). PROMOTE only at >= 30 forward signals
with the 95% CI of the return on premium above 0. Next: confirm with real SPXW option bars (IBKR) when available.

## Earlier onset on 1m bars (`x1m.py`)
Same idea on 1m (30-min range break, bar range >= 2x / 3x, optional VIX against, 10-min cooldown). The VIX filter
again doubles the event rate (lift 1.7-2.3 in both years), but the modelled option P&L is ~0 in both years
(M3+VIX +1.7 / -0.3 pts, t < 1): the earlier 1m signals are noisier and do not beat the 5m EXPVIX. Keep 5m.

## VIX-led early warning (`xvix.py`, 2026-12-07)
A VIX 5m shock (>= 2x / 3x its recent mean move) flags SPX explosions in the opposite direction with a ~1.5-2.2x lift
in both years, also before SPX breaks its range (PRE). But the modelled option bought at that moment loses in 2026
(-0.8 to -2.1 pts at 30 min, t down to -4); 2025 was +0.1..+2.1. Earlier warning, but the move does not pay the
premium on average. EXPVIX (SPX acceleration confirmed + VIX against) stays the only candidate.

## Long out-of-sample test (`xlong.py`, pre-registered in PR #146, run 2026-12-07)
Data limitation found only after the fetch: the Dukascopy VIX CFD starts in 2022, so only 2022-2024 (3 of the 13
planned years) can be tested; US500 5m exists for 2012-2024 (branch data/long-5m).
| year | signals | event lift | modelled option P&L at 30 min |
|---|---|---|---|
| 2022 | 38 | 1.05 | +6.09 pts (t=2.5) |
| 2023 | 84 | 3.47 | +1.05 (t=1.4) |
| 2024 | 67 | 0.65 | -0.73 (t=-1.2) |
Pooled 2022-2024: n=189, +1.43 pts, t=2.20; positive in 2 of 3 years. With 2025 (+4.4) and 2026 (+0.4): 4 of 5
years positive. The pre-registered rule (>= 9 of 13 years) cannot be met with 3 years and prints FAIL; it is not
rewritten after seeing the data. Honest reading: INCONCLUSIVE, mildly supportive (pooled t 2.2) but uneven (2024
negative, detection lift < 1 in 2024). The live alert stays on only because the owner asked for it, labelled
experimental; the forward shadow test (30 signals) remains the deciding test.
