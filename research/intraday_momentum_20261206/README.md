# Intraday momentum (first half-hour predicts last half-hour, Gao et al. 2018): absent in 2025-26

Rule (pre-registered, one variant): at 15:30 NY trade the last half-hour in the direction of the prior-close -> 10:00
return; exit 15:59; 0.5 pt cost. Dukascopy US500 1m. `python imom.py <dir with duka/ and DIX.csv>`.
Result: all days -0.40 pts (2025, n=246) / -0.97 pts (2026, n=216), win 49% / 44%. Low-GEX days and large first
half-hour moves are also negative in both years (the large-move split uses the full-sample median; negative anyway).
The published effect (1993-2013 SPY) does not hold on SPX in 2025-26. No alert.
