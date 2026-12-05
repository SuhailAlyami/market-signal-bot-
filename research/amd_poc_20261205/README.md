# AMD (accumulation, manipulation, distribution) + POC retest (owner video 2026-12-05): no edge

Rule: sideways range -> sweep of one side -> breakout through the other side -> first retest of the range's point of
control (POC) from the breakout side -> enter with the breakout, stop beyond, 2R / 3R.
Dukascopy US500 1m RTH 2025 vs 2026 (CFD volume, not exchange volume), 5m signal bars; range 12 or 24 bars with
width <= 3x / 4x the mean bar range; POC by volume or by time-at-price; entry = limit at the POC (stop at the sweep
extreme) or reaction close (stop at the touch bar); 90-min exit, 0.5 pt cost, 1m exits. `python amd.py <dir with duka/>`.

Result (after the review fixes of 2026-12-05: earliest entry per day, invalidation when a bar closes back beyond the
sweep): 0 of 32 variants positive in both years. The 2025 pick (12 bars, 3x, TPO, POC limit, 2R: -0.01R) is -0.07R in
2026. Reaction-close entries lose in both years (-0.2..-0.55R). The first version (without those two fixes) showed
6 of 32, also no significant variant. The 24-bar ranges are too rare to judge. No alert.
