# Frozen rules x GEX filter (owner request 2026-12-05): the filter does not help

Rules ENGULF, FVG50, LRUN, ASIA4H exactly as frozen in research/forward_shadow (ASIA4H on Dukascopy US500 CFD 15m
24h bars, research/data_us500_24h, as an ES proxy),
each alone and all three together, filtered by the previous day's GEX rank within its trailing 252 days (causal):
NONE / LOW (<1/3) / BELOWMED (<1/2) / HIGH (>2/3). R after 0.5 pt cost. The choice was made on 2025 only, then that
single choice was checked on 2026. `python gexmix.py <dir with duka/, sessions.json, DIX.csv>`.

- Chosen on 2025: FVG50 + BELOWMED (+0.29R, t=1.4, n=43) -> 2026 +0.04R (t=0.3, n=78). Fails.
- The filter flips between years: ENGULF/LRUN do better on low GEX in 2026 but worse in 2025; FVG50 the reverse.
- All three together without a filter: 2025 -0.08R, 2026 +0.20R; no GEX bucket is positive in both years with t >= 2.
- ASIA4H over two years (added 2026-12-05): NONE 2025 -0.11R (n=234), 2026 -0.05R (n=173); its positive 60-day Yahoo
  pilot does not hold. LOW/BELOWMED GEX is positive in 2025 (+0.13/+0.11R) but ~0 or negative in 2026; HIGH GEX loses
  in both years.
- All four together: GEX below median +0.09R (2025, t=0.9) / +0.10R (2026, t=1.3); not selected by the 2025 rule and
  the CI includes 0 in both years. HIGH GEX loses in 2025 (-0.22R, t=-2.8).
Conclusion: GEX predicts the size of the day's move, not the success of these entries. No change to the forward test.
