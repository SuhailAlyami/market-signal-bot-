# Data availability and latency review — Issue #16

Reviewed on 2026-10-19 using public provider documentation. No account was opened,
subscription purchased, API entitlement enabled, or order submitted. These are
documentation findings; they are **not measured live-feed performance**.

## What is usable without a new subscription?

| Source | Documented scope / limitation | Decision for Suhail Hunter |
| --- | --- | --- |
| Yahoo Finance / existing `yfinance` requests | Yahoo's [exchange coverage table](https://help.yahoo.com/kb/SLN2310.html) lists CME data with a 10-minute delay. Historical bars can also be incomplete, revised, missing, or unavailable. An ES/NQ futures proxy is not a verified contract-specific exchange feed. | Retain only for underlying research and shadow WATCH observations, with completed-bar timestamps and freshness checks. Never label it real time. A recent timestamp alone cannot establish that the underlying prices were published promptly. |
| CME public delayed quotes | The exchange's [delayed quotes documentation](https://www.cmegroup.com/market-data/browse-data/delayed-quotes.html) states that equity-index futures quotes are delayed by at least 10 minutes. The page separately advertises real-time market-data products. | Public delayed quotes cannot provide the required early ES/NQ observation stream. No public quote scraping or subscription activation was added. |
| Alpaca Basic | The [market-data plan documentation](https://docs.alpaca.markets/us/docs/about-market-data-api) describes free real-time equities coverage from IEX only, rather than consolidated US exchanges. Free options use an indicative feed. The [options data documentation](https://docs.alpaca.markets/us/docs/historical-option-data) says indicative quotes are derived rather than actual OPRA quotes, and trades are delayed by 15 minutes. Account authentication is required. | A future independently configured Basic account could supply a timely **IEX-only SPY/QQQ research feed**; this is not ES/NQ futures or consolidated equity volume. No credentials were requested and no connection was claimed. Indicative options cannot unlock executable SPX guidance. |
| Alpaca index options | Current [index-options documentation](https://docs.alpaca.markets/us/docs/index-options) includes SPX/SPXW and places option-contract market data on the existing OPRA feed. It does not include underlying spot-index market data at initial launch. Access and market-data entitlements are separate questions. | Do not claim Alpaca categorically lacks SPX contracts; equally, contract support does not prove that this repository has a legitimate live SPX options chain. No such chain was verified. |
| Databento | Its [pricing page](https://databento.com/pricing/) offers finite signup credits for historical data and describes live licensing/subscriptions. The [getting-started guide](https://databento.com/docs/getting-started/build-first-app) also documents account/API setup. | Historical credits are a possible limited research resource, **not an ongoing free real-time feed**. No signup, payment details, credit consumption, or subscription was requested. Historical replay would still need point-in-time availability assumptions. |
| Cboe public SPX delayed-quote dashboard | The [SPX dashboard](https://www.cboe.com/delayed_quotes/spx/quote_table) identifies itself as delayed and expressly prohibits automated extraction of its quote table. Only the public page's documentation was reviewed; no option table was downloaded. | Exclude this dashboard as an automated data source. Delayed displayed quotes cannot verify a live executable SPX 0DTE chain. |
| Existing IBKR readiness helper | [IBKR's API market-data documentation](https://www.interactivebrokers.com/docs/general/market-data-subscriptions/introduction) states that most securities require Level 1 subscriptions for API data. `ibkr_readiness.py` only checks an opt-in local socket and provides contract-planning metadata. | A successful socket probe proves a listening port, not authentication, entitlement, contract resolution, exchange timestamps, or live quotes. Remain unverified. No paid package or local credentials were requested. |

**Finding:** this review did not identify or verify an already accessible,
credential-free, ongoing free source for genuinely timely ES/NQ plus a live SPX
option chain. It did identify a limited potential free IEX equity research path;
that is a different instrument and market-coverage scope. There is no basis to
enable SPX strike, premium, fill, or P&L claims.

## Measuring freshness without inventing latency

For every successful fetch, preserve `requested_at`, `received_at`, provider,
symbol, interval, the newest raw bar timestamp, and the newest **completed** bar
start/end. Record timezone and whether provider timestamps label the start or
end of the interval. Exclude the still-forming bar before measuring freshness or
running detection. Preserve failures too; an HTTP response or empty frame is not
a healthy feed.

Use separate quantities:

- **HTTP duration:** `received_at - requested_at`; this measures the request,
  not market-data publication latency.
- **Completed-bar age:** `received_at - completed_bar_end`; this is the age of a
  timestamped observation when received. Closed sessions, scheduled breaks,
  holidays, and stale or absent responses must be identified separately.
- **Provider publication latency:** when the event/bar first became available
  from that provider relative to its exchange event/end time. A one-off
  historical download does not measure this. Historical bar timestamps do not
  provide historical publication/arrival times.
- **Decision age:** `decision_at - completed_bar_end`; this also includes poll
  interval, request time, and computation/scheduler delay. A 5-minute bar already
  waits for its interval to complete even with a prompt provider.

To estimate actual availability, collect a rate-limited forward series during
active sessions and record the first receipt of each new completed bar. Compare
the same resolved instrument with a legitimately entitled independent stream if
one is already available. Report the sampling interval and clock uncertainty:
polling only brackets first availability and does not yield exact exchange
latency. Checking two delayed sources against each other does not establish
either as real time. Never shift old Yahoo bars forward or back to manufacture
lead time.

Repository fetch artifacts are **historical/freshness observations only** unless
they contain this forward arrival evidence. A detector evaluated on those bars
can report event-time out-of-sample research results; it cannot claim that an
alert would have arrived before the movement or before option premiums changed.
Leave `live_feed_verified` false and alerts for experimental variants off.

## Consequence for acceptance

Software tests can verify stale-feed rejection, completed candles, timestamps,
provider failure handling, and notification behavior. They cannot demonstrate
predictive advantage or certify source latency. Untouched out-of-sample event
metrics, their uncertainty, and a forward shadow record are separate evidence.
Until both detection quality and actual arrival timing are verified, the product
remains **NOT READY** for actionable SPX 0DTE recommendations.


## Local latency/fail-closed policy

Yahoo intraday bars are research-only and delayed/unverified. Completed-bar
alerts fail closed after 120 seconds, with source and age in the message.
Boundary-aligned 60-second IBKR MCP polling reduces phase delay without
raising request rate; it does not verify provider publication latency.
Provisional Gateway 15s/30s sampled-last bars are shadow metadata only.

## Measured 2026-12-21: Yahoo ^GSPC spot vs ES=F and free alternatives

One single Yahoo chart request at 19:30 UTC during the regular session
returned `^GSPC` `regularMarketPrice` 7335.39 with `regularMarketTime`
**1 second** before receipt. Yahoo documents CME data (ES=F) as
**10 minutes delayed**, which is why the pre-open message (cash market
closed, no ^GSPC print) reads old while in-session ^GSPC reads near-live.
This matches the 2026-12-17 session record (Yahoo ^GSPC timestamp
3:51:31 PM EST read at 23:51 Riyadh).

Caveats, unchanged: Yahoo publishes no SLA for this endpoint, its terms
restrict automated collection, and HTTP 429 rate limits occur (observed
2026-12-21). `spx_spot.py` therefore labels every reading with its measured
age, rejects readings older than 120 seconds, makes one request with no
retries, and keeps `live_verified` false. It is a timing/display check,
never an order source, and it does not change readiness.

Alternatives checked the same day, none legally integrable as a faster
SPX source without an account:

| Source | Nature / delay | Decision |
|---|---|---|
| Orbex SPX500 | Broker CFD price from Orbex's own server, shown "live" on its page | CFD, not the cash index; no public data API or licence for automated extraction. Exclude. |
| Goodreturns SPX | Indian finance portal, page itself labels it "S&P 500 - (CFD)" | CFD/portal display, no API licence. Exclude. |
| Cboe delayed quotes | ~15 min delayed; dashboard prohibits automated extraction | Slower than ^GSPC and excluded already. |
| Nasdaq / CNBC | Delayed at least 15 min; automated extraction restricted | Exclude. |
| Stooq | Browser proof-of-work check observed 2026-12-18 | Do not bypass. Exclude. |
| Alpaca Basic (free account) | Real-time IEX only (SPY/QQQ proxy, ~2-3% of volume), SIP delayed 15 min, 200 req/min | Legal and fast for a proxy, but needs Suhail's own free account keys; not SPX itself. Optional future timing cross-check only. |

The real-time source Suhail already owns is his IBKR subscription.
PR #160 (IBKR MCP client identity) still awaits his merge approval, then
his one-time approval inside IBKR for `mcp.read` only.


## Fast spot wiring inventory (2026-12-21)

Measured in-session quote ages (one Yahoo chart request per symbol,
2026-12-21 19:42 UTC): ^GSPC ~1s, SPY 0.7s, ES=F 601s, ^VIX 912s,
^VIX1D 914s. Cash index/equity quotes are near-real-time; CME futures and
volatility indexes are delayed and fail the 120s freshness gate in
`spx_spot.py` (one request per symbol per 20s in-process cache, HTTP 429
reported and never retried, `live_verified` always False).

Wired to the fast ^GSPC spot as labelled context (source + age, omitted
when stale/rate-limited, never an order price, signal logic unchanged):
breakout alerts (`render_breakout.py`), EXPVIX alerts (`expvix_live.py`),
OR30 sweep alert (`or30_sweep.py`), first-hour message
(`range_alert/first_hour.py`). The month-end last-10-minutes decision price
(`range_alert/month_end_last10.py`) now reads the fast spot directly and
fails closed on a stale/rate-limited reading.

Kept on delayed/research Yahoo, labelled as such: ES=F 5m pre-open gap
(cash market closed; futures delayed ~10m), ^VIX/^VIX1D bars (~15m
delayed), SPY/^GSPC 5m completed bars where the frozen rule needs bar
structure/volume, all daily history, and every frozen Shadow candidate
collector (source unchanged to preserve forward-measurement continuity).
