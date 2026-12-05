# Three FVG types by the third candle's close (owner video 2026-12-05): the classification predicts nothing useful

Video claims (bullish; bearish mirror): T1 close inside the 2nd candle's upper wick -> returns to the gap 50% then
continues; T2 close far above the 2nd candle's high -> breakaway, no return; T3 close inside the 2nd candle's body ->
gap fills and reverses (IFVG). SPX 1m (Dukascopy 2025 / 2026 + Yahoo to 12-04), 5m and 15m, FVG completed 10:00-15:00.
`python fvg3.py <dir with duka/ and sessions.json>`.

- Returns to the 50%: T1 78% (5m), but T3 returns even more often (83%) and T2 still 53%; the differences follow from
  how far the close is from the gap, not from strength. 60-min move in the FVG direction is ~0 for every type and
  flips sign between years (e.g. T1 5m +0.37 / -1.15 pts, T2 5m +0.26 / +1.64, T3 5m +0.19 / +0.94).
- T3 does not reverse: the average move after T3 is slightly in the FVG direction, not against it.
- Trades: T2 continuation (buy the close, stop at gap bottom) -0.06..+0.06R, ~0 in both years. T3 -> IFVG short
  (close beyond the gap within 6 bars) loses in every variant after cost (5m 1R: -0.16R 2025, -0.27R 2026); before
  cost it is ~0, so fading it is no better.
- T1 is the existing frozen FVG50 rule (forward shadow test), not re-tested here.
No alert.
