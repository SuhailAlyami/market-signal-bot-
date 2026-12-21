# MIUS — Suhail Hunter: Data Contract

Status: **NOT_READY / RESEARCH_ONLY**. This contract binds every producer
and consumer of market data in the system. It changes no production
behavior by itself; existing code is migrated to it step by step, each
step measured and reported in the owner's decision format.

Core rule: event time is when the price happened at the source; receipt
time is when it reached us. Receipt time is never presented as market
time, and freshness is measured on every record, never assumed.

## 1. Common record fields (all tiers)

Every tick/bar/quote record carries:

| Field | Meaning |
|---|---|
| `source` | Exact producer, e.g. `yahoo_gspc_chart_1m`, `webull_openapi_option_snapshot`, `yahoo_es_f_chart_5m`. Never a generic "live". |
| `instrument` | `SPX_CASH`, `SPXW_OPTION`, `ES_FUTURES`, `SPY`, … ES is never labelled SPX. |
| `event_timestamp` | Source timestamp of the price/bar (UTC, ISO 8601). For bars: bar start, with `bar_seconds` and completed/incomplete flag. |
| `receipt_timestamp` | When our process received it (UTC). |
| `age_ms` | `receipt_timestamp − event_timestamp` in milliseconds, computed at receipt. Negative beyond clock tolerance ⇒ `INVALID`. |
| `session` | `premarket` / `regular` / `afterhours` / `closed`, America/New_York calendar incl. holidays and early closes. |
| `quality_status` | One of §3. |
| `raw_ref` | Pointer to the preserved raw payload (first-received archive) for audit. |

Preserve failures too: an HTTP error, empty payload, or 429 is a record
with `quality_status=INVALID` and the provider status, not a silent gap.
On HTTP 429 the caller stops asking that provider; no retry loops.

## 2. Tier records

### Tier 1 — SPX cash (`^GSPC`, reference)

`price`, plus common fields. Current producer: `spx_spot.py`
(`regularMarketPrice` / `regularMarketTime`, 1-minute chart endpoint).
Measured 2026-12-21 in-session age ≈1 s; that measurement does not
upgrade the status (see §3). Pre-open there is no cash print: Tier 1
records are `INVALID`/absent, and pre-open context comes from Tier 4
with its delay labelled.

### Tier 2 — SPXW 0DTE options (Webull OpenAPI, if proven)

`symbol`, `strike`, `expiry`, `call_put`, `bid`, `ask`, `last`,
`volume`, plus common fields. Rules:

- Never invent bid/ask/last/volume. Missing field ⇒ record is
  `OPTIONS_DATA_UNAVAILABLE` for that contract; no contract may be
  named in any message without live bid, live ask, timestamp, and a
  valid symbol.
- Strike window is centred on the Tier 1 `^GSPC` spot, never on a
  SPY×10 approximation.
- Until the Webull gate in `docs/NEW_ARCHITECTURE.md` §5 passes
  (secrets, OPRA entitlement, cloud-run proof, measured latency), the
  whole tier reports `OPTIONS_DATA_UNAVAILABLE` and the detector runs
  without it.

### Tier 3 — TradingView (auxiliary)

Pine alerts and chart levels inside the owner's account. Not a
structured feed: nothing from Tier 3 enters the feature engine unless
extraction reliability and timestamp accuracy are proven and recorded.
Tier 3 can corroborate; it cannot be the sole source of truth.

### Tier 4 — ES=F futures (auxiliary context only)

`price`/bars with common fields, `instrument=ES_FUTURES`. Yahoo CME
data is documented 10 minutes delayed; measured 601 s on 2026-12-21.
Uses: overnight/premarket context, futures direction as a named
feature. Forbidden: substituting for `^GSPC`, merging ES timestamps
into SPX series, recording ES as SPX, or presenting ES age as SPX age.

Auxiliary named features (SPY/QQQ volume, VIX, sectors, breadth) follow
the same common fields with their own instrument names and ages. VIX
from Yahoo measured ≈912 s old: `DELAYED` context only.

## 3. Quality gate

| Status | Condition | May be used for |
|---|---|---|
| `LIVE_VERIFIED` | Entitled feed, event+receipt timestamps present, measured age within the tier threshold, arrival logging proves prompt publication over forward sessions. | TRIGGER alerts (with detector state + complete features). |
| `DELAYED` | Timestamps present and honest, but age above threshold or provider-documented delay (ES=F, VIX). | Context features, labelled with age. Never a trigger price. |
| `RESEARCH_ONLY` | Historical bars, fresh-but-unverified quotes (current `^GSPC` spot: `FRESH_UNVERIFIED` in code), shadow observations. | Research, shadow measurement, context lines with source+age. Never executable alerts. |
| `INVALID` | Missing/future timestamps, stale beyond hard limit (120 s for spot context), malformed payload, provider error/429, closed-session print presented as current. | Nothing. Fail closed; log and drop. |

Current mapping: `^GSPC` spot = `RESEARCH_ONLY` (fresh-measured,
unverified, no SLA, terms restrict automated collection). Nothing in
the system is `LIVE_VERIFIED` today, so no TRIGGER alert may fire under
the new policy until an entitled, arrival-proven feed exists (IBKR
read-only MCP after PR #160 + owner consent is a candidate, not a
promise; Webull options likewise unproven).

Thresholds: spot context hard-reject age > 120 s (existing
`MAX_AGE_SECONDS`); future tolerance 5 s. Any change to a threshold is
a measured decision in the owner's format, not a config tweak.

## 4. Bars and clocks

- Bar timestamps label bar **start** unless the producer documents
  otherwise; record `bar_seconds` and exclude the still-forming bar from
  detection and freshness claims.
- Completed-bar age, HTTP duration, provider publication latency, and
  decision age are different quantities (see `docs/DATA_SOURCES.md`);
  report them separately. Polling brackets first availability; it does
  not yield exact exchange latency.
- All stored timestamps UTC; display Asia/Riyadh and America/New_York
  explicitly. Session boundaries from the NYSE calendar.
- Rate discipline: at most one request per symbol per 20 s in-process
  (existing cache), boundary-aligned polling, no hammering, 429 = stop.

## 5. Signal and alert records

Every detector transition (`NO_SIGNAL/WATCH/SETUP/TRIGGER/CONFIRMED/
INVALIDATED`) is logged with: state from/to, event timestamp of the
triggering record, receipt timestamp, decision timestamp, feature
snapshot, data quality of every input, and invalidation condition.
Alert emission additionally requires `LIVE_VERIFIED` + `TRIGGER` +
complete required features, and the message carries SPX, direction,
current price, trigger time, expected move, confidence, data
freshness, evidence, invalidation, status.

## 6. Decision record for this contract

- What was tested? Contract design against the audited code paths
  (`spx_spot.py`, alert paths, shadow collectors, Webull probe).
- On what data? `main` at `ee2755d`; measured ages from 2026-12-21.
- How many sessions? 0 new; single-session freshness measurements only.
- Result? One record shape, four quality states, fail-closed mapping of
  today's feeds. No feed is `LIVE_VERIFIED` yet.
- OOS? No — contract, not performance.
- Improvement magnitude? None claimed numerically; it makes lead-time
  and freshness claims auditable instead of asserted.
- Worth merging? Yes, documentation only.
- Verdict: **ACCEPT** (contract); feed verification itself is
  **NEEDS_MORE_DATA** (forward arrival logging) and Webull options are
  **BLOCKED** until entitlement/cloud proof.
