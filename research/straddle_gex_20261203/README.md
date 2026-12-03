# 0DTE ATM straddle at 10:30 NY, held to close, by prior-day GEX (research only, NOT READY)

Price model: straddle = K * SPX * VIX1D/100, K calibrated on ONE real IBKR quote (SPXW 2026-12-03 7375 C 15.7 + P 15.5 = 31.2
at 10:30, SPX 7376.5, VIX1D 12.05). 1 pt cost. Data: Yahoo ^GSPC/^VIX1D 1h (bar starting 09:30 closes 10:30), SqueezeMetrics GEX (previous session).

Result (results.txt): all days ~0. Prior-day GEX < 0: 2025 n=9 +44 (CI includes 0), 2026 n=11 +28 CI[+1,+55].
GEX high days: negative. Several subsets were inspected (multiple testing), calibration is a single point, so NOT proven.
Next: collect real 10:30 SPXW ATM straddle prices daily (IBKR) to test whether K differs on low-GEX / high-VIX1D days.
