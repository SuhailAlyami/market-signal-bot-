# Frozen rules x GEX filter (owner request 2026-12-05): the filter does not help

Rules ENGULF, FVG50, LRUN exactly as frozen in research/forward_shadow (ASIA4H left out: needs ES overnight bars),
each alone and all three together, filtered by the previous day's GEX rank within its trailing 252 days (causal):
NONE / LOW (<1/3) / BELOWMED (<1/2) / HIGH (>2/3). R after 0.5 pt cost. The choice was made on 2025 only, then that
single choice was checked on 2026. `python gexmix.py <dir with duka/, sessions.json, lrun/lrun.py, gexmix/DIX.csv>`.

- Chosen on 2025: FVG50 + BELOWMED (+0.29R, t=1.4, n=43) -> 2026 +0.04R (t=0.3, n=78). Fails.
- The filter flips between years: ENGULF/LRUN do better on low GEX in 2026 but worse in 2025; FVG50 the reverse.
- All three together without a filter: 2025 -0.08R, 2026 +0.20R; no GEX bucket is positive in both years with t >= 2.
Conclusion: GEX predicts the size of the day's move, not the success of these entries. No change to the forward test.
