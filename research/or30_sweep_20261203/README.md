# OR30 sweep + CISD (2026-12-03)

Live: `or30_sweep.py`, workflow `.github/workflows/or30_sweep.yml`. One alert a day at most.

## Rule
Opening range = 09:30-09:55 NY 5m bars. From 10:00 to 11:30, the first 5m close back inside the range after a sweep
beyond it decides the day (above -> PUT, below -> CALL). Needs CISD (close beyond the open of the last opposite candle
since 10:00) and risk >= 1 pt. Stop = sweep extreme, target = 2R, exit at the close.
Filter: range width >= 0.412 % of the first open, chosen on 2005-2012 only (tercile of 5 features + direction/day).

## Data
- 2005-2020: Oanda SPX500_USD 1m (CFD), from github.com/FutureSharks/financial-data, resampled to 5m.
- 2026-08-17 .. 2026-12-02: ^GSPC 5m from branch data/spx-collection + data/history-20261114 (76 sessions).

## Results (R per trade, net of 0.5 pt)
| | 2005-2012 | 2013-2020 | Aug-Dec 2026 |
|---|---|---|---|
| no filter | -0.17 (n=494) | +0.06 (n=317) | -0.05 (n=21) |
| width >= 0.412 % | +0.07 (n=247) | +0.05 ±0.24 (n=126) | +1.23 (n=4, 3 wins) |

Positive in all three periods, but every interval includes 0. EXPERIMENTAL; size small.
