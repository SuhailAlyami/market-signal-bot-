# MIUS — Suhail Hunter: Validation Plan

Status: **NOT_READY / RESEARCH_ONLY**. No detector is declared successful
unless it beats its baseline out of sample with measured positive lead
time. If it does not beat the baseline: **REJECT**, not "promising".

Every experiment ends in exactly one verdict — `ACCEPT`, `REJECT`,
`BLOCKED`, or `NEEDS_MORE_DATA` — reported in the owner's format:

1. What did we test?
2. On what data?
3. How many sessions?
4. What is the result?
5. Is the test OOS?
6. How large is the improvement (vs baseline, same scope)?
7. Is it worth merging?

## 1. What counts as proof of "early"

The product claim is detection **before** the move. Proof requires all
of:

- A pre-registered move definition (direction, magnitude threshold in
  points or ATR fraction, horizon) frozen before evaluation.
- Detector transitions logged with event, receipt, and decision
  timestamps (`docs/DATA_CONTRACT.md` §5), so lead time =
  move-start time − TRIGGER decision time is computable per signal.
- Forward arrival evidence for the feed: first-receipt logging during
  live sessions. Historical bar timestamps alone cannot prove an alert
  would have arrived before the move or before option premiums changed.
- Comparison against baselines on the identical scope (§3).

A detector that fires after the move is a description, not a detector,
however high its hit rate.

## 2. Metrics (every evaluation reports all)

- Hit rate, precision, recall.
- False signals per session; missed moves.
- Lead time: average and median, plus distribution (a mean carried by
  one session is not evidence).
- Maximum adverse excursion (MAE) and maximum favorable excursion (MFE)
  after TRIGGER, in SPX points.
- Expected move vs realized move; direction accuracy per horizon
  (5m / 15m / 30m / session) for UP/DOWN/SIDEWAYS.
- Net result after costs where a trade-like evaluation is used: at
  least two cost levels (existing convention: 1 and 2 SPX points),
  with bootstrap interval and per-session stability (halves, folds,
  largest-session share).
- Performance by market regime (volatility level, trend/range day,
  gap size, session phase). A pooled total that hides regime failure
  is not acceptable.
- Data quality during evaluation: share of records per quality status,
  measured age distribution, gaps, 429s. Sessions with no eligible
  fresh data are coverage gaps, reported separately from zero-signal
  sessions.

## 3. Baselines (must beat, same data, same scope)

- Previous direction / majority class.
- Opening range breakout.
- VWAP side.
- First candle direction.
- Random where appropriate (seeded, reported).
- The frozen shadow candidates already measuring forward (H-family,
  TikTok T1, VOLUME_CONFIRM_OR) are reference points, not baselines to
  retune. Their gates stay as frozen; changing a frozen candidate's
  data source or rules restarts its count from zero.

Feature work proceeds one element at a time against the baseline, in
the permanent comparison registry, originals untouched. Improvements
found on consumed data are hypotheses; cross-instrument checks are
proxy evidence reported per instrument, never proof on SPX.

## 4. Protocol

1. **Freeze before computing.** Hypothesis, features, thresholds, move
   definition, horizons, costs, and pass gate written down before the
   evaluation runs. No selection after seeing results; no tuning on the
   holdout; no merging post-hoc winners and calling it proof.
2. **In-sample** develops the idea. **Out-of-sample** judges it.
   **Walk-forward** where data permits (expanding window, embargo
   between train and test). Consumed periods are labelled consumed.
3. **Forward shadow** for anything that passes historical gates: frozen
   rules, new sessions only, count from zero, sample size and pass
   conditions set in advance, no orders, no real money, no tuning on
   forward data. Existing gates (e.g. 100 signals / 40 sessions,
   precision ≥35%, net positive at 1 and 2 points, bootstrap lower
   bound > 0 for the H-family; 50 forward trades for TikTok T1 and
   VOLUME_CONFIRM_OR) remain in force for those candidates.
4. **Lead-time gate.** A candidate claiming "early" must show median
   lead time > 0 out of sample / forward, with false-signals-per-session
   and precision reported beside it. Earlier but wrong is not better.
5. **Options claims** require real SPXW bid/ask at decision and exit
   (strike, quote age, sizes). Until Tier 2 is proven, evaluations are
   in SPX points and no premium/P&L claim is made. Indicative or
   modelled option prices do not unlock contract recommendations.
6. **Alert gate.** Telegram/iPhone TRIGGER alerts only when data
   quality is `LIVE_VERIFIED`, state is `TRIGGER`, and required
   features are complete. Until a feed earns `LIVE_VERIFIED`, alerts
   stay research-labelled with source and age, or silent.
7. **Status honesty.** Project status stays `NOT_READY` /
   `RESEARCH_ONLY` / `BLOCKED` / `LIVE_VERIFIED` as earned. Passing
   tests, a clean merge, a frozen candidate, or a finished round is
   never reported as success; reports lead with proven benefit or state
   plainly that there is none yet.

## 5. Known evidence baseline (so new work does not re-litigate)

- Original detector: killed as an alert/trading tool by the decisive
  test (2026-12-18); improvement rounds 1–9 produced frozen shadow
  candidates, none passed the net-of-cost gate historically.
- Broad strategy search reached 40,093 strategies with 0 passing the
  owner's gate (net win rate @2 ≥64%, n≥50, positive net, stable);
  closest VOLUME_CONFIRM_OR 60.4% (n=91, +7.78 @2), now in forward
  shadow. Variants on consumed data carry selection bias until forward
  measurement.
- TikTok T1 order-block: 67.9% (19/28) historical on 59 sessions,
  small sample, in forward shadow to 50 trades.
- Live-method encoding of the 2026-12-17 trade failed historically
  (36.8%, net −2.79 @2). One winning trade is not a method.
- Feed freshness measured 2026-12-21: `^GSPC` ≈1 s, SPY 0.7 s,
  ES=F 601 s, VIX ≈912 s in-session. Fresh ≠ verified; Yahoo 429
  observed the same day.

## 6. Next measurable steps (in order)

1. Forward freshness/arrival logging for `^GSPC` during sessions
   (age distribution, gaps, 429 rate) — decides whether Tier 1 can
   ever support TRIGGER timing claims. Verdict target: ACCEPT/REJECT
   the feed for early detection, with numbers.
2. Direction baseline (opening range / VWAP / first candle / majority)
   frozen and scored per horizon on untouched sessions.
3. One feature at a time vs baseline, registry-logged.
4. Detector state machine in shadow with transition logging; lead-time
   distribution vs baseline.
5. Webull Tier 2 proof run (owner secrets + OPRA entitlement + cloud
   execution) or documented BLOCKED.
6. Only then: alert policy activation review.

## 7. Decision record for this plan

- What was tested? Validation design against existing gates, frozen
  candidates, and the evidence record above. No new backtest.
- On what data? Repository at `ee2755d` and prior measured results.
- How many sessions? 0 new.
- Result? One protocol: freeze, baseline, OOS/walk-forward, forward
  shadow, lead-time gate, honest status.
- OOS? Not applicable to a plan; every future claim must state its OOS
  status explicitly.
- Improvement magnitude? None claimed.
- Worth merging? Yes, documentation only.
- Verdict: **ACCEPT** (plan); detector proof remains
  **NEEDS_MORE_DATA**.
