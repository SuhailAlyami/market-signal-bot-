# AMD (accumulation, manipulation, distribution) + POC retest (owner video 2026-12-05): no edge

Rule: sideways range -> sweep of one side -> breakout through the other side -> first retest of the range's point of
control (POC) from the breakout side -> enter with the breakout, stop beyond, 2R / 3R.
Dukascopy US500 1m RTH 2025 vs 2026 (CFD volume, not exchange volume), 5m signal bars; range 12 or 24 bars with
width <= 3x / 4x the mean bar range; POC by volume or by time-at-price; entry = limit at the POC (stop at the sweep
extreme) or reaction close (stop at the touch bar); 90-min exit, 0.5 pt cost, 1m exits. `python amd.py <dir with duka/>`.

Result: 6 of 32 variants positive in both years (chance level), none with t >= 2. The 2025 pick (12 bars, 4x, TPO,
POC limit, 2R: +0.06R) is +0.05R in 2026 (t=0.5), avg points ~0. Reaction-close entries lose in both years
(-0.1..-0.4R). The 24-bar ranges are too rare to judge. No alert.
