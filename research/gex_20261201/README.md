# Dealer gamma (GEX) and SPX explosion days (2026-12-01)

SqueezeMetrics daily GEX (prior session) vs today |C-O| >= 0.75 m (m from VIX, so effects are beyond VIX).
Terciles fixed on 2011-2018 (cuts 1.56e9 / 2.71e9), measured on untouched 2019-2026:
GEX low tercile 34% explosion days (median range 1.03 m) vs high tercile 15% (0.74 m); GEX < 0: 36% vs 19%.
Inside the high-VIX tercile: GEX low 34% vs GEX high 15%. Walk-forward AUC 2019-26: VIX+chg+gap 0.591 -> + GEX 0.650.
Magnitude only, not direction. Run: .github/workflows/research_gex.yml (squeezemetrics.com is blocked in the dev sandbox).
