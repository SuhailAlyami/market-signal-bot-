# Sweep -> MSS -> FVG -> engulfing (owner video 2026-12-06): no proven edge

Rule: sweep of the last low, market structure shift (close above the last structure high) with an FVG in that move,
first return into the FVG, strong engulfing candle -> buy; stop under the FVG; target the next liquidity (prior high)
(short mirror). SPX 1m (Dukascopy 2025 / 2026 + Yahoo Nov-Dec), 5m / 15m, sweep of the 10- or 20-bar low, target
liquidity or 2R, 0.5 pt cost, 1m exits, earliest trade per day. `python smf.py <dir with duka/ and sessions.json>`.

Result: the full setup is rare (11-54 trades a year on 5m, almost none on 15m). The 2025 pick (5m, 10-bar, 2R:
+0.12R, n=54) is -0.18R in 2026. The liquidity-target variants are positive in both years but on tiny samples and
fade in 2026 (5m 10-bar: +0.82R n=28 -> +0.08R n=18; t <= 1.9). Not enough to freeze as a candidate. No alert.
