---
name: spx-research
description: Project state, rules and research memory for the SPX 0DTE signal bot (owner Suhail). Load at the start of any session on this repo, before research, alerts or answering the owner.
---
# SPX research — handoff (state at 2026-12-05)

## Owner and rules (always)
- Reply in short Arabic. Owner wants profitable SPX 0DTE calls; standing authorization: merge anything that truly serves
  the project without asking. Report to the owner ONLY a proven success (or a short honest status when asked).
- Never invent prices, option quotes, results or confidence. No real orders. No paid data/services without consent.
  Never ask for or accept passwords/keys in chat (keys go to GitHub Secrets).
- Test out of sample, keep negative results in `research/`. Beware intrabar look-ahead (see ICT grid below).
- Owner lost money; do not encourage trading without a proven edge.
- 2026-12-06 owner gave standing authority: act, fix and merge without asking; keep developing until a real,
  proven success; the system must keep running on GitHub (free: Gemini review/audit, forward shadow, alerts) if the
  Claude subscription ends. Claude on GitHub: .github/workflows/claude.yml (needs secret CLAUDE_CODE_OAUTH_TOKEN).
  Weekly Claude research turn: trigger trig_01L9txgDSZ8HqFJ9GRw47anS (Saturday 16:23 Riyadh).
- 2026-12-05 owner chose: continue research quietly in the background. Do not report routine negatives; message
  only on a forward-test verdict (PROMOTE/DROP) or a genuinely proven result, or when asked.

## Infrastructure
- Morning message `range_alert/daily_range.py` (GEX tier, VIX1D, news-day flag: first Friday = likely jobs report,
  FOMC days from federalreserve.gov), first hour `range_alert/first_hour.py`, month-end `range_alert/month_end_last10.py`,
  breakout alert `render_breakout.py` + `worker/src/index.js` (monitoring only: proven NO edge, PR #108).
- Data: 24h US500 CFD 15m 2024-12..2026-12-05 in research/data_us500_24h (Dukascopy is blocked from the session;
  fetch via a one-off GitHub Actions run with npx dukascopy-node). `data/spx-collection` branch (daily Yahoo ^GSPC 1m in sessions.json, ES/NQ/SPY 1m raw), Dukascopy US500 1m
  2025-01..2026-11-10 at `data/archive/dukascopy/spx_history/GSPC/*.csv.gz` on branch `cursor/early-explosion-lead-e4c9`,
  GEX `https://squeezemetrics.com/monitor/static/DIX.csv`, Yahoo chart API (^GSPC, ^VIX, ^VIX1D, ES=F; 1h 730d, 15m 60d).
- IBKR MCP (only inside a chat session, not in CI): SPX index contract 416904 exchange CBOE (REALTIME); SPXW chains via
  get_option_parameters; only unexpired contracts have bars. bls.gov blocks bots; cboe.com blocked.
- `gh api` REST only (create PR: POST repos/SuhailAlyami/market-signal-bot-/pulls; merge: PUT .../pulls/N/merge).
- Tests: `cd range_alert && python3 -m pytest -q`; `python3 -m pytest -q tests/test_render_breakout.py`;
  `cd worker && node --test test/worker.test.js`; `cd research/forward_shadow && python3 -m unittest test_rules`.

## Established findings (2025-26 unless noted)
- Intraday direction ~random (next-bar same sign 49.4%). Size is predictable: |r| autocorr 0.35, VIX1D vs rest-of-day
  range log-corr 0.70. Prior-day GEX predicts explosion days (|C-O| >= 0.75 m): low/neg 34-36% vs high 15%;
  2026 top-20% GEX-risk days 31% vs bottom 0%. Extra pre-open features (VIX1D/VIX, jobs, gap) do not beat GEX.
- Jobs-report Fridays: big-move rate up (high GEX 37% vs 24%, 2019-26; absent 2012-18). FOMC days: no difference.
- 0DTE premium at 10:30 ~fairly priced: buying ATM straddle ~0 overall, loses on high-GEX days (2026 -5 pts, CI<0);
  GEX<0 days +24..+38 pts but CI includes 0 (n~10/yr). Short iron fly: no edge. RV/IV filter: no edge.
  Real calibration (calibration.csv): straddle = K*SPX*VIX1D/100, K 0.0351 (12-03), 0.0383 (12-04).
- Month-end last 10 min against month-to-date: 17/22 (small sample, alert live).
- FAILED (no edge): momentum, gap continuation (^GSPC open is stale = artifact), pin to round strikes, high-GEX late
  fade (~2 pts, fails 2024), reach-level trades, confluence, adaptive condition-combo engine (0 survivors both ways),
  breakout alert (edge was in-bar volume look-ahead), TikTok: prev-day box trap, 4H-open (RTH), IFVG, CISD, OB6,
  3-steps, ICT grid of 240 sweep variants (an apparent edge was a fill-bar bias; after 1m resolution: none),
  liquidity run vs sweep video (48 continuation variants, 11 positive both years = chance; PR #111),
  frozen rules x prior-day GEX rank filter (choice on 2025 fails on 2026; filter flips between years),
  ASIA4H over 2y of 24h US500 bars (-0.11R / -0.05R), Asia/London range sweep at NY open (0 of 36 variants).
- Research folders: research/{straddle_gex_20261203, adaptive_engine_20261204, breakout_causal_20261204,
  engulf_sweep_20261204, pdbox_20261204, liquidity_run_20261205, gex_mix_20261205, asia_london_20261205, fvg50_20261205, h4open_20261205, ict_grid_20261205} (some on branch
  research/adaptive-engine-20261204 and research/straddle-calib).

## Open work
1. Forward shadow test (merged, `.github/workflows/forward_shadow.yml`, daily 03:30 UTC, read-only): frozen rules
   ENGULF (15m sweep+engulf, 50% limit, 1.5R), FVG50 (15m), ASIA4H (ES, Asia 4H candle bias), LRUN (5m FVG spanning prior-day high/low, 50% limit,
   1R; added 12-05, ~2-3 trades/month). Verdict fixed:
   PROMOTE at >= 30 forward trades with 95% CI lower bound of avg R > 0, else DROP. Only then make it a live alert.
2. Daily real 0DTE calibration: at/after 10:30 NY pull SPXW ATM call+put 30m bar close via IBKR, VIX1D 10:30, prior
   GEX; append to research/straddle_gex_20261203/calibration.csv; re-test the GEX<0 straddle idea.
3. New owner videos: extract frames with ffmpeg (fps=24/duration, tile 6x4), restate the rule, test on Dukascopy
   2025/2026 + Yahoo Nov-Dec, 0.5 pt cost, resolve limit fills on 1m bars, report briefly in Arabic.
4. Forward shadow paper trades go to Telegram after each session (research/forward_shadow/notify.py).

## Research backlog (weekly turn takes the first open item; mark done with the result and PR number)
LIVE (owner 2026-12-07 asked to adopt it; long test 2022-24 inconclusive: +6.1/+1.1/-0.7 pts, pooled t 2.2): EXPVIX Telegram alert in the breakout-live job (expvix_live.py), labelled
experimental/unproven, max 3 a day, no option quotes; turn off with repo variable EXPVIX_ALERTS=off if DROPped.
FOCUS (owner 2026-12-06): early detection of big intraday moves/explosions. No messages to the owner until a method
is proven (Telegram only on PROMOTE). research/explosion_detect_20261206: acceleration breakout (EXP) has a stable
~1.6x lift (2x on low-GEX days) but is not profitable on the underlying.
- [x] Option pricing + direction filters (PR below): EXPVIX (VIX against the break) positive in both years
      (+4.4 / +0.4 pts per modelled option), frozen in the forward shadow; not proven.
- [ ] (done above) Price EXP/EXPL signals as 0DTE ATM option buys (premium from calibration K x SPX x VIX1D/100 scaled by sqrt of
      remaining time; Yahoo ^VIX1D daily) and test if the option payoff beats the premium, 2025 -> 2026.
- [x] Direction filter for EXP (QQQ, VIX, day trend, prior close): only VIX helps. ES/NQ agreement, 15m trend, prior-day close location; must lift precision in both years.
- [x] Earlier onset on 1m: same 2x lift with VIX, option P&L ~0 both years; no better than 5m EXPVIX.
- [ ] EXPVIX with real SPXW option bars (IBKR, only unexpired contracts: record live signals' option prices).
- [ ] EXPVIX exits: hold 15/30/60 min vs trailing exit; only on the forward data once n >= 30 (no new tuning on 2025-26).
- [ ] Long 0DTE straddle at the open (09:35) vs 10:30 on prior-day GEX rank < 1/3 days; cost from calibration K.
- [ ] ES vs NQ 1m lead-lag (does NQ lead ES by 1-3 min?) on Yahoo ES=F/NQ=F 1m; trade SPX direction only if lead > cost.
- [ ] Overnight gap fill on high-GEX days using 24h US500 bars (gap = 09:30 open vs 16:00 prior close).
- [ ] VWAP-reversion on high-GEX days (CFD volume as weight), 1m fills, 2025/2026.
- [ ] Quarter-end / options-expiry (3rd Friday) close behaviour, like the month-end rule.
- [x] Opening-range breakout on low-GEX days: no edge (2025 pick +0.09R -> 2026 -0.01R; low GEX worse). orb_gex_20261206
