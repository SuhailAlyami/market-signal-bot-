# Sweep -> MSS -> FVG, entry at CE, target prior-day high (owner video 2026-12-07): no edge

Same model as research/sweep_mss_fvg_20261206 with a limit entry at the gap midpoint (CE), stop under the sweep
low and the prior-day high as target (also 2R / 3R). 5m / 15m, 10- or 20-bar sweep, Dukascopy 2025 / 2026 + Yahoo
Nov-Dec, 0.5 pt cost, 1m fills (stop in the fill minute = loss). `python smce.py <dir with duka/ and sessions.json>`.
Result: 1 of 9 variants positive in both years (5m 3R: +0.06 / +0.07R, t=0.4, i.e. ~0). The 2025 pick (5m, 20-bar,
target prior-day high: +0.17R) is -0.24R in 2026. No alert.
