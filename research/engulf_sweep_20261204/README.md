# TikTok "engulfing candle after liquidity sweep" (owner video 2026-12-04)
Dukascopy US500 2025-26, 5m and 15m, sweep lookback 5/10/20, target 1-2R, entry next open or 50% limit.
5m: ~0 both years. 15m: 2025 negative/zero, 2026 positive in every variant (n 16-58; best CI barely above 0).
Sign flips between years -> regime-dependent, not proven. Candidate for live shadow only (Dec 2026+ is a third, untouched period).

## Pre-registered forward test (frozen 2026-12-04, before any data after 12-04 exists)
Rule frozen: TF=15m, sweep lookback L=5, entry = limit at the engulfing bar's 50% within 6 bars, stop beyond the
engulfing bar, target 1.5R, exit after 60 min, 10:00-15:00 NY, SPX (Yahoo ^GSPC 1m from data/spx-collection).
Already-untouched period 2026-11-11..12-03 (16 sessions): n=5, avg +0.79R, 4/5 winners (too few to judge).
Forward test = sessions after 2026-12-04 from data/spx-collection sessions.json:
  git show origin/data/spx-collection:sessions.json > /tmp/s/sessions.json
  python3 engulf_forward.py /tmp/s 15 5 1.5 limit 2026-12-04
Decision rule (fixed now): promote to a live alert only if >= 30 forward trades with avg R > 0 and 95% CI lower
bound > 0; otherwise drop. No parameter changes.
