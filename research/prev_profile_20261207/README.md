# Previous-day volume profile (POC / VAH / VAL) rejections (owner video 2026-12-07): no proven edge

Rule: prior-day POC and 70% value area from 1m CFD volume; a bar that touches a level and closes back = rejection,
trade away from the level, stop beyond the bar, 2R; optional filter = prior-day direction. 5m / 30m, Dukascopy
US500 2025 / 2026, 0.5 pt cost. `python vp.py <dir with duka/>`.
Result: 1 of 12 variants positive in both years (chance level). The 2025 pick (5m value-area, with trend: +0.15R)
is -0.11R in 2026. 30m POC with trend is ~0 in 2025 (+0.01R) and +0.44R in 2026 (t=2.2, n=50): one good year only,
not a candidate. No alert.
