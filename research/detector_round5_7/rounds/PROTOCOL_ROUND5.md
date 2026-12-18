# Frozen protocol — detector round 5 (written before any round-5 calculation)

Date frozen: 2026-12-18, before the 2026-12-18 New York session opens
(05:54 NY at freeze time; forward counts for both candidates are zero).
Suhail's instruction: keep improving, do not stop. Render/messaging is
out of scope; this round is detection logic only. No orders, NOT READY
until a forward gate passes on unseen sessions.

## Part A — H4+H6 as second parallel forward-shadow candidate

Definition exactly as round 4 combination A, frozen now for forward
measurement only (its round-4 numbers were post-hoc on a consumed
period and earn nothing by themselves):

- Features: 31 base features (detection_fix) + 10 microstructure
  proxies (round-2 H4: clv, wick_up, wick_dn, log_range, parkinson6,
  amihud, signed_vol_proxy, ret_vol_corr6, range_pos12, gap).
- Timing model: logistic P(explosion onset within 30m), direction
  model logistic P(up); both C=0.1, class_weight balanced, standardized.
  Score = P(timing30) * |2P(up)-1|; side from direction model.
- Fit ONCE on all 49 cached sessions through 2026-12-17 (2187 rows,
  same row set as rounds 2/4). Threshold = 90th percentile of training
  scores. Coefficients/threshold written to shadow/h4h6_frozen.json.
  No refit, retune, or feature change during forward measurement; any
  change resets this candidate's count to zero.
- H6 adaptive exit unchanged: entry next bar open; exit first 5m close
  within 30m at favorable >= +0.18% of decision close (take) or
  adverse >= 0.12% (stop); else 30m close.
- Forward rules identical to frozen H2+H6: sessions after 2026-12-17
  only, decision bar end 10:00-15:00 NY, bar age <= 20 minutes,
  30-minute spacing between this candidate's signals, delayed Yahoo
  5m research data labelled as such, entry/exit recorded with net
  after 1 and 2 points. Separate files data/h4h6_*.jsonl; the frozen
  H2+H6 candidate, its config, and its files are not touched.
- Gate identical to H2+H6: no promotion look before n>=100 signals
  across >=40 new sessions; then full round-2 gate (precision >=35%
  and above baselines, recall audited >=15%, median lead >=10m,
  false <=2/session, mean net @1 and @2 > 0, session-bootstrap lower
  bound > 0, concentration <=50%). Passing earns SPXW bid/ask shadow
  research only, never orders or READY by itself.
- Feature parity check required before integration is accepted:
  shadow feature builder must reproduce training features on cached
  bars with max abs diff 0.0 (same standard as round 3).

## Part B — one new hypothesis, one part changed

Best candidate so far is H4+H6 (round 4: precision 40.8%, recall
21.8%, mean net +0.94 @1 / -0.06 @2, bootstrap lower -2.51, folds
3/5). Its detection metrics pass; its economics fail at cost 2.

Hypothesis H7 (fixed here, before calculation): change ONLY the H6
take-profit from +0.18% to +0.24% of decision close. Stop (-0.12%),
30m time exit, features, models, threshold rule, spacing, and signal
selection are identical to round-4 A. Rationale stated in advance:
the take currently caps every winner exactly at the explosion barrier
while direction accuracy was 61.8%, so continuation beyond the barrier
is truncated; a wider take is the single change that can raise mean
gross without touching detection. The known risk, also in advance:
fewer takes trigger and more trades ride to stop/time exit.

Evaluation identical to rounds 2/4: cached Yahoo 5m, 49 sessions,
expanding walk-forward (25 train, 5-session folds, 30m embargo),
24 test sessions, 142 explosion episodes, costs 1 and 2 points,
session-cluster bootstrap 5000 seed 42, same baselines, same gate
(n>=50; precision >=35% and above both baselines; recall >=15%;
median lead >=10m; false <=2/session; mean net @1>0 and @2>0;
bootstrap lower @1 >0; >=60% folds positive; concentration <=50%).

This period is consumed: even a gate pass earns only a future forward
shadow candidacy decision, never promotion, orders, or READY. H7 is
reported whatever the outcome; no parameter rescue, no second variant
in this round. H7 does not alter either frozen shadow candidate.

## GitHub

Tested code (shadow H4+H6 module/config/tests/collector integration,
round-5 protocol/code/results) is uploaded to
SuhailAlyami/market-signal-bot- via branch + PR and merged only after
CI passes, under Suhail's standing authorization to upload anything
that may improve the project. If an approval card appears it is
requested, not bypassed. No secrets, no raw data dumps.
