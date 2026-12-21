# MIUS — Suhail Hunter: Direction Baseline Protocol (frozen)

Status: **NOT_READY / RESEARCH_ONLY**. Frozen **2026-12-22**, before any
scoring on forward sessions. Changing any rule, band, horizon, or
decision time below restarts the forward count from zero.

Purpose: an interpretable yardstick. A future direction/explosion
detector is only an improvement if it beats these baselines on the
identical scope, out of sample, with measured lead time
(`docs/VALIDATION_PLAN.md`). No orders, no alerts, no contract advice.

## Baselines (code: `direction_baseline.py`)

| Baseline | Rule (point-in-time snapshot only) |
|---|---|
| `majority` | Previous session direction (UP/DOWN/SIDEWAYS); SIDEWAYS if unknown. |
| `opening_range` | Price above first-15-minutes high ⇒ UP; below its low ⇒ DOWN; inside ⇒ SIDEWAYS. |
| `vwap_side` | Price above session VWAP ⇒ UP; below ⇒ DOWN; equal/missing ⇒ SIDEWAYS. |
| `first_candle` | First 5-minute candle close vs open sign; flat/missing ⇒ SIDEWAYS. |

Missing inputs fail closed to SIDEWAYS. No baseline uses ES=F as SPX,
future bars, or the still-forming bar.

## Scoring (frozen)

- Decision times: 09:45, 10:30, 12:00, 14:00 America/New_York, regular
  sessions only, on sessions **after 2026-12-22** (forward, untouched).
- Horizons: 5m, 15m, 30m, and session close, from the decision price.
- Actual label from realized move in SPX points with frozen SIDEWAYS
  bands: 5m ±2, 15m ±3, 30m ±4, session ±5 points.
- Report per baseline × horizon: n, accuracy, per-class counts,
  accuracy by regime (gap size, volatility level, session phase), and
  data-quality share of the snapshots used. Sessions with no eligible
  fresh `^GSPC` data are coverage gaps, reported separately.
- Minimum judgment sample: **40 forward sessions**. Before that the
  verdict is `NEEDS_MORE_DATA`, whatever the running accuracy says.
- A candidate feature/detector must beat the best baseline on the same
  scope by **≥5 percentage points** accuracy at its claimed horizon
  and show median lead time > 0 to be `ACCEPT`ed for shadow; otherwise
  `REJECT`. One feature at a time, registry-logged.

## Arrival logging (companion step)

`mius_arrival_log.py` logs one
`^GSPC` arrival record per scheduled run inside the regular session:
event/receipt timestamps, `age_ms`, session, quality
(`RESEARCH_ONLY` fresh-unverified, `INVALID` stale/429/malformed).
One request per run, no retry on 429, no request outside the regular
session, no alert. This produces the age distribution, gap, and 429
evidence that decides whether Tier 1 can support TRIGGER timing claims.
It does not make the feed `LIVE_VERIFIED`. Scheduling note: a GitHub
Actions workflow for this logger (5-minute cron window, script-gated to
the regular session, artifact retention) was prepared with this change
but the GitHub integration refused to write `.github/workflows/*`
(HTTP 403, resource not accessible by integration), so scheduled
collection is **BLOCKED** until the owner adds that workflow file or
grants workflow write access; the logger itself runs manually/cloud
with one command and is fully unit-tested.

## Decision record

- What was tested? Baseline definitions and arrival-log record/summary
  logic, unit-tested with injected fixtures (no network in tests).
- On what data? Synthetic fixtures only; measured feed ages from
  2026-12-21 (`^GSPC` ≈1 s in-session) motivated, but do not score, this.
- How many sessions? 0 forward sessions scored yet.
- Result? Frozen protocol + logger implemented; no performance claim.
- OOS? The protocol is forward-only by construction; results will be
  OOS when the 40-session sample exists. Nothing is OOS-proven today.
- Improvement magnitude? None claimed (no baseline score exists yet).
- Worth merging? Yes as research instrumentation, if CI passes; it
  changes no production alert behavior.
- Verdict: **NEEDS_MORE_DATA** (feed arrival evidence and baseline
  scores); implementation itself is ready for owner merge decision.
