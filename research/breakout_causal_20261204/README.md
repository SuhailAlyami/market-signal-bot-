# Live breakout alert: the backtest edge is look-ahead (2026-12-04)

`render_breakout.trades()` enters at the box edge INSIDE the breakout bar but requires that whole bar's volume >= 2x:
volume is only known when the bar closes, so a person can never get that entry. On Dukascopy US500 2025-26 (5m from 1m,
tick-volume proxy), first alert a day:
- as backtested (edge entry + full-bar volume): +0.27 R (2025, n=76), +0.29 R (2026, n=66), CIs exclude 0;
- without the volume filter at the edge: 0.00 / -0.02 R (n=247/216): the "edge" is the in-bar volume look-ahead;
- as alerted (entry at the close of the breakout bar): +1.2 / -0.4 SPX pts, CIs around 0; ATM 0DTE option estimate
  (BS, K=0.0367 from real IBKR quotes) +2% / -16% of premium;
- causal 1m entry with pro-rated in-bar volume (1.0/1.5/2.0x): all ~0.
Conclusion: no tradeable edge. Alert text changed to say so; it stays monitoring-only (owner finds it useful to watch).
