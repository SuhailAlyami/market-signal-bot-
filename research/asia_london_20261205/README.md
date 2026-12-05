# Asia / London range sweep at the New York open (popular ICT version): no edge

Owner request 2026-12-05. Asia range = 20:00-00:00 NY, London = 02:00-05:00 NY (Dukascopy US500 CFD 15m, 24h,
research/data_us500_24h); trades on the same instrument's 1m RTH bars, 5m signals 09:30-11:30 NY, 2025 vs 2026.
Variants: level ASIA / LON / BOTH x all or only levels untaken 05:00-09:30 x entry (sweep-bar close, engulfing close,
or BREAK = follow the break as a continuation baseline) x 1R / 2R; stop at the sweep extreme, 60-min exit, 0.5 pt cost.
`python asialon.py <dir with duka/> <repo root>`.

Result: 0 of 36 variants positive in both years. The best 2025 variant (ASIA untaken, follow the break, 1R: +0.08R)
is -0.07R in 2026. Reversal after sweeping the Asia or London high/low at the NY open loses or is ~0 in both years;
following the break is no better. No alert.
