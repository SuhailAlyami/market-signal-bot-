# Option Levels / GEX / Zero Gamma: minimum dataset and kill-or-keep test (spec, 2026-12-01)

Scope: one question only. **Did intraday Option Levels / GEX / Zero Gamma improve early detection of large SPX moves versus
Suhail Hunter's price-only baseline, out of sample?** This is a spec; nothing has been run and no data has been bought.

## 0. What the video actually claims (DeepCharts "Option Levels" vs "Option Levels Advanced", @abdullah_qadhi)
- Horizontal strike levels drawn on SPX/ES 5-minute charts. Green = positive GEX, red = negative; the number of triangles
  shows magnitude. The yellow line is **Zero Gamma**: above it the market "tends to calm/compress", below it it is volatile.
- **Option Levels (basic):** GEX(V) = gamma x volume, under a stated assumption that dealers are **short puts / long calls**.
  Works for SPY/SPX/QQQ/NDX. Uses end-of-day OI. Self-described as an estimate.
- **Option Levels Advanced:** GEX(MM) from Cboe data, with "real-time OI" (OI R.T.) instead of OI EOD.
  SPX only, 0DTE/OPEX aware. Settings: data source "Gamma (Call - Put)", expiration "All expirations",
  "Include Carry or Open Interest", number of strikes.
- **Use:** explicitly "not an entry signal". Watch price at a level: bounce, reversal, slowing, or acceleration.
- **Not specified:** exact formula, the sign convention per contract, how "real-time OI" is built, thresholds.
  So any reproduction is an approximation of the idea, not of the proprietary indicator.

## A) Exact data specification
Universe:
- SPXW (PM-settled) contracts expiring the same day (0DTE).
- One end-of-day all-expiry snapshot per day, used only for the "all expirations" GEX variant.

Intraday table, one row per contract per minute:

| field | why |
|---|---|
| `ts` (minute close, America/New_York) | join key to our SPX 1m sessions |
| `root` (SPXW), `expiration`, `strike`, `option_type` (C/P) | contract id |
| `bid`, `ask` (NBBO at the minute), `bid_size`, `ask_size` | mid price for IV/gamma; spread/premium-inflation cost |
| `volume` (minute), cumulative `volume` | GEX(V) variant; trade-flow estimate of intraday OI change |
| `open_interest` (OCC, start of day) | the only official OI; it is published once per day |
| `iv`, `delta`, `gamma` (vendor) **or** compute from mid | gamma per contract; recomputed by us to audit vendor values |
| `underlying_bid/ask` or SPX index value at `ts` | gamma and Zero-Gamma re-pricing |

Strike window: every listed strike within **±200 SPX points of that day's 09:30 open**, fixed for the day.
- That is 81 strikes at 5-point spacing, times C/P: about 162 contracts.
- It covers 0DTE gamma, which is concentrated within about 1-1.5% of spot, plus a day that travels about 2.7%.
- The window is not recentred during the day: no look-ahead.

Frequency: 1-minute, 09:30-16:00 NY. A 5-minute version is derived from it, not bought separately.

Positioning data (needed to avoid **assuming** dealer short gamma):
- Daily, by strike and expiry, for SPXW: buy/sell × open/close volume by origin (customer, professional customer,
  broker-dealer, firm). Market maker = the remainder.
- An intraday (10-minute) version if available.

End-of-day all-expiry snapshot:
- Per contract: strike, expiry, type, OI, IV, gamma.
- Strikes within ±10% of spot, expiries up to 60 days.
- One row set per day.

## B) Best source
1. **Cboe DataShop (official, SPX/SPXW are Cboe-exclusive products)**
   - Interval quotes with calculations (1-minute bid/ask with IV/Greeks): intraday table.
   - Option EOD Summary: OI, volume, EOD quotes and calcs. This is the start-of-day OI and the EOD all-expiry snapshot.
   - Open-Close Volume Summary, daily and intraday: the positioning table. Only this lets us measure dealer sign instead of
     assuming it.
   - **Verify the exact product names, fields and price on the DataShop pages before buying.** They are paid: owner
     consent required.
2. **Cheaper alternative (not official)**
   - ThetaData or ORATS for 1-minute SPXW quotes, daily OI and Greeks.
   - Good enough for gamma × OI and Zero Gamma, but they have **no positioning data**. With them the dealer sign can
     only be assumed, and the test must then try fixed conventions (below).
3. **Free, forward only**
   - IBKR (connected): bars and snapshots for unexpired SPXW only. Expired 0DTE disappears, so collection must happen
     before each day's expiry.
   - Webull OpenAPI with the OPRA non-display entitlement, same limitation.
   - Either way, 40 sessions means about 8 weeks of collection. Use this only if the history cannot be bought.
4. SqueezeMetrics daily GEX (free, already used): daily only, so it cannot answer an *intraday early-warning* question.
   It has already been tested at the daily level (research/gex_20261201).

## C) Exact files/fields to obtain
For each session in the sample (section D):
1. `spxw_0dte_1min_<date>.csv` with the intraday fields above, strikes from open−200 to open+200, 09:30-16:00.
2. `spx_eod_summary_<date>.csv`: all SPX/SPXW expiries ≤ 60 DTE, strikes ±10%, with fields
   `expiration, strike, type, open_interest, volume, iv, gamma` and the underlying close.
   This gives the next day's start-of-day OI and the all-expiry gamma profile.
3. `spxw_open_close_<date>.csv`: per strike/expiry/type, with fields
   `cust_buy_open, cust_sell_open, cust_buy_close, cust_sell_close` (and the same for pro customer, broker-dealer, firm).
   The intraday 10-minute version is optional.

Join:
- Each `ts` (NY minute) maps to our SPX 1m session bar.
- Event labels come from our SPX 1m data, with a basis check: per session, median |our SPX − option-file underlying|
  must be under 1 point, or the session is flagged.

## D) Estimated amount of data
- 40 complete RTH sessions, two contiguous blocks chosen from our own daily data (not by outcome inside the block):
  - **Block A, 20 sessions, 2025-11-06 → 2025-12-04:** used only to fix the few parameters.
  - **Block B, 20 sessions, 2026-05-20 → 2026-06-17:** untouched test. It is the 2026 window with the most large-move
    days (7). Block A has 5.
- Intraday rows: about 162 contracts × 390 minutes × 40 sessions ≈ **2.5 M rows**, which is a few hundred MB as CSV.
  EOD and positioning files are small.
- Intraday 30-minute events (definition below) are far more numerous than the 12 daily large-move days. Expect roughly
  2-6 per session, so a few hundred events. That is enough to compare capture rates.

## E) Test protocol (fixed before looking at any option data)
**Event (large move):** a minute t₀ such that SPX moves ≥ **0.5·m** within the next 30 minutes.
- m = prev_close · VIX_prev / 100 / √252, about 50 SPX points at VIX 22.
- **Onset** = the first minute in that window where the move has reached 0.15·m in the event's direction.
- Events closer than 30 minutes merge.

**Warnings compared.** Each is evaluated only on data available at the minute: OI from the prior close, quotes up to t.
- **Baseline (price-only, existing):** the live breakout detector (6-bar box + 2.0× volume, SPY 5m) plus a
  volatility-expansion trigger (5-minute range > 2× its 20-bar mean). Same code, no retuning.
- **G1, Zero Gamma regime:** spot crosses from above to below Zero Gamma.
  - Zero Gamma is the spot S* where Σ sign·γ(S*)·OI·100·S*²·0.01 = 0.
  - γ is re-priced on a grid of ±200 pts with each contract's own IV at t.
- **G2, level proximity:** spot within k points of the strike with the largest negative net GEX. k is fixed on Block A
  from {5, 10, 15}.
- **G3, combination:** baseline OR (G1/G2), to measure *added* value.

**Dealer sign variants** (stated, never silently assumed):
- S1, convention: dealers long calls and short puts, i.e. calls +, puts −, as in the video.
- S2, measured: the dealer position is the negative of the cumulative customer + pro-customer open−close net from the
  Open-Close data, up to the prior close.
- S3, volume-weighted GEX(V) as in the basic indicator.
- Only S1 and S3 are possible without Open-Close data.
- One variant is chosen on Block A only. Block B is judged once.

**Metrics on Block B:**
- Capture rate: events with a warning between 30 minutes before onset and the onset itself.
- Median lead time: onset minus warning time.
- False alarms per session: warnings with no event in the next 60 minutes.
- Missed events.
- All of the above **at matched false-alarm rate** against the baseline.
- Uncertainty: session-block bootstrap with 95% confidence intervals.

**Premium-inflation check:**
- For each captured event, the ATM 0DTE straddle mid at warning, at onset, and at event peak.
- The bid-ask spread is charged on entry and exit.
- An early warning is only useful if straddle_mid(warning) ≤ 0.9 · straddle_mid(onset).

**No-look-ahead checks (automated):**
- OI is always the prior close.
- Quotes are ≤ t.
- The strike window is fixed at the open.
- Event labels use future prices, and those are never used as inputs.

## F) Decision (fixed now)
**KEEP**, meaning collect forward live and consider alerts, only if on Block B **all** of these hold:
- Capture rate of G3 ≥ baseline + **15 percentage points** at equal or lower false alarms per session, and the bootstrap
  95% CI of the difference excludes 0.
- Median lead time ≥ baseline + **5 minutes**.
- On the median captured event, the warning came before the premium inflated: straddle(warning) ≤ 0.9 × straddle(onset).
- The same sign of improvement held on Block A. The chosen dealer-sign variant was the one picked on A.

**REJECT** if any of these fail, if the improvement exists only for a sign variant chosen after seeing Block B, or if it
disappears after spreads. A clear failure kills the idea. Nothing is retuned on Block B.

## Data reality check
- Intraday OI does not exist officially. OCC publishes OI once per day.
- "Real-time OI" in the video is an estimate built from trade flow. The test reproduces it only as an estimate, using
  open/close volume, and labels it so.
- Gamma per contract is reliable from quotes. The **dealer sign is not observable** without Open-Close positioning data,
  and even with it the market-maker share is inferred as a remainder.
- So GEX and Zero Gamma can be reconstructed *approximately*. The test reports results per sign variant rather than
  presenting one GEX as truth.
