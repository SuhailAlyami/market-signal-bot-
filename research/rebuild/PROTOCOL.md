# Frozen rebuild protocol — 2026-12-18

Written before downloading the fresh dataset or viewing its outcomes.

## Question
Can a causal multi-asset probability model identify SPX direction over the next
30 minutes well enough, after abstention and a 1-point round-trip cost, to
justify a later forward-shadow test with real SPXW bid/ask? This is an
underlying-direction test, not option P&L.

## Data
Yahoo chart API, `range=60d`, `interval=5m`, delayed/research-only:
^GSPC, ES=F, NQ=F, SPY, QQQ, ^VIX, ^VIX1D, ^TNX, DX-Y.NYB, CL=F, GC=F,
AAPL, MSFT, NVDA, AMZN, META, GOOGL, AVGO, BRK-B, JPM, TSLA.
Raw JSON and receipt metadata are preserved. No secrets, purchase, scraping
bypass, or claim of real-time availability.

## Decision points and features
Every completed 5m bar ending 10:00–15:00 America/New_York.
Features use only bars ending at or before decision time:
- 5/15/30/60m log returns for SPX, ES, NQ, SPY, QQQ, VIX, VIX1D, TNX,
  DXY, oil, gold.
- Megacap breadth: mean 15m return and fraction positive.
- SPX 5m range / trailing 12-bar mean range; SPX return z-score versus
  trailing 12 bars; distance from session VWAP proxy using SPY price/volume.
- SPY/QQQ/ES/NQ log volume versus trailing 12-bar median.
- Minutes since 09:30 scaled.

## Model and walk-forward
- Label: sign of SPX close-to-close return over next 30 minutes.
- Logistic regression, standardized features, C=0.1, class_weight=balanced.
- Expanding walk-forward: first 25 sessions train; then test blocks of
  5 sessions, refit before each block. Drop final 30 minutes of train at
  each boundary (embargo).
- Abstention threshold fixed by rule: 80th percentile of train confidence
  max(p,1-p), computed only on that fold's train set.
- Non-overlapping trades: after a selected trade, skip 30 minutes.
- Entry: next 5m SPX open. Exit: SPX close 30 minutes after entry bar start.
- Costs: 1.0 SPX point primary; 0.5 and 2.0 sensitivity.
- Baselines: no trade; 15m SPX momentum sign at every decision point with
  same non-overlap/cost; always-long at every decision point.

## Metrics and gate
Selected n, coverage, directional accuracy, mean/total net points,
false-direction rate, session-cluster bootstrap 95% CI, fold stability,
largest-session concentration.
Proceed to forward shadow only if all hold: n>=50, accuracy>=55%,
mean net after 1pt >0, bootstrap lower bound >0, positive mean in at least
60% of test folds, and no session contributes >50% of positive-session sum.
Otherwise: no promotion; report the blocker/data needed.
