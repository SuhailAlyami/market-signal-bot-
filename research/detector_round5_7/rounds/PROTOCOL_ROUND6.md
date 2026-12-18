# Frozen protocol — detector round 6 (written before any round-6 calculation)

Date frozen: 2026-12-18, before that day's NY session. Suhail: keep
improving, one measured change at a time, do not soften the gate.

Hypothesis H8: change ONLY the selection threshold quantile from 0.90
to 0.925 relative to H7 (H4 microstructure features, timing30 x
direction score, take +0.24%, stop -0.12%, 30m time exit, 30m
spacing). Rationale in advance: H7 detection passes but the
session-bootstrap lower bound is -2.35; stricter abstention trades
signal count for precision/quality. Known risk: n may fall below 50.

Evaluation identical to rounds 2/4/5: cached Yahoo 5m delayed data,
49 sessions, expanding walk-forward (25 train, 5-session folds, 30m
embargo), 24 test sessions, 142 episodes, costs 1 and 2 points,
session bootstrap 5000 seed 42, same baselines and same gate.
Consumed period: a pass earns only a forward-shadow candidacy
decision, never promotion/orders/READY. Reported whatever happens;
no rescue variant in this round. Frozen shadow candidates untouched.
