# MIUS — Suhail Hunter: New Architecture

Status: **NOT_READY / RESEARCH_ONLY**. Research and signal detection only.
No orders, no automated trading, no real-money recommendation. This document
changes no production behavior; it records an audit of `main` at `ee2755d`
(PR #166) and the target design ordered by the owner on 2026-12-22.

Goal: the earliest honest SPX move detector possible, with numeric proof
that it detects the move **before** it happens (measured lead time), not
after. Not a complex system for its own sake. Cloud-first, iPhone-first,
no permanently running PC.

## 1. Audit of the current repository (2026-12-22)

Repository shape at audit time: 230 Python files, 46 test files under
`tests/`, 26 GitHub Actions workflows (11 cron-scheduled), plus `research/`,
`range_alert/`, `tradingview/`, `webull_check/`, `worker/`, `gamma_radar/`.

### Keep (fits the new architecture)

| Component | Why it stays |
|---|---|
| `spx_spot.py` (PR #164/#166) | Yahoo `^GSPC` cash spot, measured age on every reading, rejects readings older than 120 s, one request per symbol per 20 s, HTTP 429 never retried, `live_verified` always `False`. This is the seed of Tier 1 + the quality gate. |
| `operational_gate.py`, `operational_health.py` | Fail-closed readiness gating; executable alerts already require evidence that does not exist yet. |
| `detector_metrics.py` | Journal metrics / false-trigger proxy; basis for lead-time accounting. |
| `research/shadow/`, `research/detector_round5_7/shadow/` | Frozen forward-shadow candidates (H2+H6 … H4+H11, TikTok T1, VOLUME_CONFIRM_OR) with protocols. Do not retune; they are the forward-measurement record. |
| `range_alert/` | Pre-open range message, first-hour, OR30, month-end, explosion-day probability (`explosion.py`, walk-forward logistic, 2020–2026 untouched in its research basis). Wording fixed in PR #163/#165. |
| `render_breakout.py`, `expvix_live.py`, `or30_sweep.py` | Live alert paths now carrying the fast `^GSPC` spot line with age (PR #166). |
| `webull_check/feasibility.py` + `webull_check.yml` | Market-data-only Webull OpenAPI probe (SPY snapshot/bars latency, SPXW contracts + bid/ask). Unproven until run with the owner's secrets and OPRA entitlement; see §5. |
| `tradingview/*.pine` | Visual/alert layer inside the owner's TradingView account (`suhail_hunter_spx.pine`, `month_end_last10.pine`, `Suhail_Hunter_ES.pine`). Auxiliary verification only. |
| GitHub Actions workflows | The cloud execution layer already in use; no PC dependency for the alert paths above. |
| `docs/DATA_SOURCES.md` | Honest latency/licensing review; its fail-closed policy carries over. |

### Old / superseded (do not build on; retire gradually, delete nothing yet)

| Component | Problem under the new spec |
|---|---|
| `explosion_detector.py` | SPY/QQQ breakout watcher, 5-minute completed bars, 12-minute max bar age. Wrong instrument as primary, structurally late. |
| `gateway_hunter.py`, `gateway_relay.py`, `gateway_spx_probe.py`, `hunter_session.py`, IBKR gateway paths | Depend on a local Gateway/PC session. Owner constraint: no permanent PC. IBKR MCP read-only (`mcp.read`) remains a possible entitled feed, pending PR #160 merge approval + owner's one-time IBKR consent; it is not the architecture's foundation. |
| `hunter_research.py`, `hunter_runtime.py`, `market_signal_bot.py` | Large monoliths mixing research, runtime, and messaging; hard to test per layer. New code goes in small modules per §3. |
| `asia_watch.py`, `early_globex_watch.py`, `us_watch.py`, `es_signal_plan.py` | ES/Globex-centric watches. ES is demoted to auxiliary context (Tier 4). |
| `gamma_radar/`, GEX research under `research/gex_*` | Gamma features without a verified live positioning source. Spec: no assumed dealer positioning/GEX. SqueezeMetrics daily GEX in the pre-open message is labelled previous-session context only. |
| `shadow_tradingagents/` | Separate experiment; not part of the detector path. |
| One-off `research/*_2026*` folders | Consumed-period studies. Keep as record; new hypotheses must not tune on them and claim OOS. |

### Where ES=F is depended on today

Production/context paths: `range_alert/daily_range.py` (pre-open implied
open — cash market closed, delay labelled), `asia_watch.py`,
`early_globex_watch.py`, `es_signal_plan.py`, `github_signal_delivery.py`,
`hunter_runtime.py`, gateway modules. Research/shadow paths:
`research/shadow/collect_shadow.py`,
`research/detector_round5_7/shadow/collect_shadow.py` and round scripts,
`research/rebuild/run_rebuild.py`, `research/forward_shadow/rules.py`,
`research/spx_collection/collect_yahoo_spx.py`. In all of these ES=F must
remain a separately named auxiliary variable with its own timestamps;
never recorded as SPX, never merged into SPX timestamps.

### Where SPY/QQQ are depended on today

`explosion_detector.py` (primary — to retire), `market_signal_bot.py`,
`render_breakout.py` (volume/context), `range_alert/daily_range.py`,
`us_watch.py`, `backtest_explosion.py`, shadow collectors (SPY volume is
the VOLUME_CONFIRM_OR confirmation feature — a feature, not the traded
instrument), `webull_check/feasibility.py` (SPY snapshot test and a
`SPY × 10` approximation used only to pick a strike window; that
approximation must be replaced by the `^GSPC` spot before any options
use). SPY/QQQ may remain named features; SPX cash is the reference.

### Wrong or risky assumptions about "SPX live" found

1. Yahoo `^GSPC` spot age was measured ≈1 s in-session on 2026-12-21
   (SPY 0.7 s, ES=F 601 s, VIX ≈912 s). That is a measurement, not an
   SLA: Yahoo publishes no latency guarantee for this endpoint, automated
   collection is restricted by its terms, and HTTP 429 rate limits occur
   (observed 2026-12-21). Therefore `live_verified` stays `False` and no
   alert may call this feed verified-live. Freshness must be measured and
   recorded on every reading, per `docs/DATA_CONTRACT.md`.
2. A recent timestamp alone does not prove prompt publication
   (`docs/DATA_SOURCES.md`). Lead-time claims require forward arrival
   evidence (first-receipt logging), not historical bar timestamps.
3. Pre-open there is no cash print; the implied open from delayed ES=F
   carried an 11-point error on 2026-12-21 (expected 7334, actual ≈7345).
   PR #165 shifts range levels by the actual open difference; the
   pre-open message must keep labelling ES delay.
4. VIX/VIX1D from Yahoo measured ≈912 s old: delayed context only,
   fails the 120 s freshness gate by design.

### What exists today: direction and explosion detection

- Direction: no unified UP/DOWN/SIDEWAYS engine with horizon and
  calibrated confidence. Pieces exist: pre-open historical-frequency
  bias + expected range (`range_alert/daily_range.py`), first-hour
  message, OR30 sweep, month-end last-10 rule, rebuild logistic model
  (research, failed its gate), frozen shadow candidates. Confidence
  numbers shown to the owner are historical frequencies, labelled as
  such since PR #163.
- Explosion: `range_alert/explosion.py` estimates pre-open probability
  that |close − open| ≥ 0.75 × expected move (walk-forward; top-decile
  days 35–37% explosions vs 21% base on its research basis). Intraday
  early detection exists only as frozen shadow candidates measured
  forward; there is no NO_SIGNAL/WATCH/SETUP/TRIGGER/CONFIRMED/
  INVALIDATED state machine with logged transitions yet. That state
  machine is new work, after ingestion + quality gate.

### What can connect to ^GSPC now

Already connected: breakout/EXPVIX/OR30 alerts, first-hour message,
month-end decision price, operational health. Next: the feature engine
reads only quality-gated `^GSPC` ticks/bars (see DATA_CONTRACT), and the
direction baseline consumes the same stream. Historical `^GSPC` bars
remain research data with completed-bar rules.

## 2. Data tiers

- Tier 1 — SPX cash: Yahoo `^GSPC`. Fields: price, event timestamp,
  receipt timestamp, age_ms, session, source status. Reference price
  for everything. Freshness measured per reading, never assumed.
- Tier 2 — Options: SPXW 0DTE via Webull OpenAPI **only if** it actually
  permits the required access (see §5). Fields: symbol, strike, expiry,
  call/put, bid, ask, last, volume, timestamp, freshness, data status.
  Never invent bid/ask. If unavailable: `OPTIONS_DATA_UNAVAILABLE`, and
  no contract recommendation. The detector must not depend on this tier
  from day one; options confirm, they do not lead, until a historical
  relationship is proven.
- Tier 3 — TradingView: auxiliary verification / indicators / levels
  inside the owner's account. Never the sole source of truth. Pine
  alerts are notifications, not a structured feed into Python.
- Tier 4 — ES=F: auxiliary only — overnight/premarket context, futures
  direction. Separate variable, separate timestamps, delay labelled.
  Never a substitute for `^GSPC`, never recorded as SPX.

## 3. Target architecture and build order

```
DATA SOURCES        ^GSPC | Webull SPXW | TradingView | ES=F (aux)
      |
DATA NORMALIZER     one record shape per tier (DATA_CONTRACT.md)
      |
QUALITY GATE        LIVE_VERIFIED / DELAYED / RESEARCH_ONLY / INVALID
      |
FEATURE ENGINE      direction, momentum, volatility, structure, VWAP,
                    options (if verified), regime
      |
SIGNAL ENGINE       NO_SIGNAL -> WATCH -> SETUP -> TRIGGER ->
                    CONFIRMED / INVALIDATED, every transition logged
      |
VALIDATION ENGINE   backtest, OOS, walk-forward, lead-time analysis
      |
ALERT ENGINE        Telegram / iPhone, only LIVE_VERIFIED + TRIGGER
```

Priority order is fixed: (1) ingestion, (2) timestamp verification,
(3) feature engine, (4) direction model, (5) early-move detector,
(6) backtesting, (7) OOS testing, (8) alerts, (9) dashboard last.
No dashboard before the engine is proven.

Direction engine output, per horizon (5m / 15m / 30m / session):
`UP | DOWN | SIDEWAYS`, confidence 0–100 (calibrated or labelled
uncalibrated), expected high, expected low. Start from an interpretable
baseline (previous direction, opening range, VWAP, first candle,
majority class). Test features one at a time against the baseline:
opening structure, VWAP displacement, ATR, momentum/acceleration, range
compression→expansion, volume where available, overnight/futures
context, intraday trend, volatility regime, distance from key levels,
first-X-minutes behavior, price velocity, FVG/liquidity concepts only
where data permits, options activity only if verified, gamma only with
a real measurable source. Combinations, never a single indicator.

Early explosion detector stages: `NO_SIGNAL` (nothing), `WATCH` (early
changes worth watching), `SETUP` (several features agree a large move
is plausible), `TRIGGER` (a clear testable condition met), `CONFIRMED`
(move already started and confirms), `INVALIDATED` (hypothesis failed).
The system must not say "SPX rose strongly, therefore BUY" — that is
late by construction. Every transition is logged with event and receipt
timestamps so lead time is measurable.

## 4. Alert and status policy

- Alert only if `data_quality == LIVE_VERIFIED` **and**
  `detector_state == TRIGGER` **and** required features are present.
  Message: SPX, direction, current price, trigger time, expected move,
  confidence, data freshness, evidence, invalidation, status.
- No option contract is mentioned without live bid, live ask, timestamp,
  and valid symbol.
- Project status is always one of `NOT_READY`, `RESEARCH_ONLY`,
  `BLOCKED`, `LIVE_VERIFIED`. `READY` is forbidden until the validation
  gates in `docs/VALIDATION_PLAN.md` pass. Current status:
  **NOT_READY / RESEARCH_ONLY** — `^GSPC` is fresh-measured but
  unverified, options data is unproven, and no detector has beaten its
  baseline out of sample with positive lead time.

## 5. What is needed from Webull and TradingView

Webull (Tier 2 gate, currently BLOCKED on proof): owner's OpenAPI
app key/secret in GitHub Secrets (never in chat), OPRA Non-Display
entitlement for SPXW snapshots, 2FA token handling that survives cloud
runs, and a test from GitHub Actions proving: contracts near the money
resolve, bid/ask are real and timestamped, latency is measured, and no
fixed-IP or terms condition blocks cloud execution. If any condition
blocks it, document the blocker; do not work around it. Until then:
`OPTIONS_DATA_UNAVAILABLE`.

TradingView (Tier 3): keep Pine scripts as the owner's visual/alert
layer. Needed from it: nothing structural. Any future structured use
must prove extraction reliability and timestamp accuracy first; screen
visibility is not an API.

Skydiv / MIUS: no Skydiv integration, code, or credentials exist in this
repository (zero matches). It may be tested later as an observation
layer only, and only after proving latency, timestamp accuracy,
extraction reliability, session stability, reconnect behavior, rate
limits, cloud runnability, and structured delivery into Python. Until
that proof exists it is a UI layer, and the project must not depend on
it. Decision: **BLOCKED** (nothing to test yet).

## 6. Decision record for this audit

- What was tested? Repository audit only — inventory of data sources,
  ES=F/SPY/QQQ dependencies, direction/explosion components, and the
  Webull/TradingView/Skydiv surfaces. No strategy was backtested here.
- On what data? Code and docs on `main` at `ee2755d`; measured feed ages
  from 2026-12-21 recorded in `spx_spot.py` (^GSPC ≈1 s, SPY 0.7 s,
  ES=F 601 s, VIX ≈912 s, in-session).
- How many sessions? 0 new sessions; freshness figures are single-session
  measurements, not a latency distribution.
- Result? Architecture and contracts defined; production behavior
  unchanged. Detector quality remains unproven.
- OOS? No — this is an audit, not a performance test.
- Improvement magnitude? None claimed. It removes ambiguity about what
  is reference data vs auxiliary data before new code is written.
- Worth merging? Yes as documentation only; it gates all later work.
- Verdict: **NEEDS_MORE_DATA** for the detector itself (forward
  freshness logging + baseline comparison come next); **ACCEPT** for
  this architecture/contract/validation documentation.
