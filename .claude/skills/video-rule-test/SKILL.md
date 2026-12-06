---
name: video-rule-test
description: Turn an owner's trading video (TikTok/YouTube mp4) into a precise rule and test it honestly on SPX data. Use whenever the owner sends a trading video or describes a chart pattern to test. Load spx-research first for project rules.
---

# Video -> rule -> honest out-of-sample test

A skill stores the procedure, not an edge. Every rule must earn its place out of sample.

## 1. Read the video
```
S=<scratchpad>; F=<mp4>; mkdir -p $S/vN
D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$F")
ffmpeg -v error -y -i "$F" -vf "fps=24/$D,scale=360:-1,tile=6x4" -frames:v 1 $S/vN/tile.jpg   # then Read the image
```
Restate the rule in one paragraph: level/context, trigger, entry, stop, target, invalidation, time window.
If the video is not a trading rule, say so briefly and do nothing else.

## 2. Data (Dukascopy is blocked from the session; use the repo copies)
- RTH 1m US500 2025-01..2026-11-10: `git archive origin/cursor/early-explosion-lead-e4c9 data/archive/dukascopy/spx_history/GSPC | tar x -C $S/duka`
- Yahoo ^GSPC 1m after 11-10: `git show origin/data/spx-collection:sessions.json > $S/sessions.json`
- 24h US500 15m (Asia/London): `research/data_us500_24h/us500_m15_bid.csv.gz`
- Loader/aggregator to reuse: `research/liquidity_run_20261205/lrun.py` (exec the part before `days=load()`; minute
  dict values are (open, high, low, close)). Prior-day GEX: squeezemetrics DIX.csv (rank in trailing 252 days).
- More 24h data: one-off GitHub Actions run with `npx dukascopy-node` that commits the file (see PR #115).

## 3. Test rules (always)
- Few variants (8-48) fixed BEFORE looking: timeframe, entry type, target. Include a no-filter baseline.
- Train 2025, test 2026, Yahoo Nov-Dec as extra; choose the variant on 2025 only, judge it once on 2026.
- 0.5 pt cost; stops/targets on 1m bars; limit fill minute counts the stop, not the target; stop first if both.
- Earliest trade per day per variant; invalidation exactly as the video says; no future bars in any signal.
- Report: n, avg R after cost, t, how many variants are positive in both years vs chance (about 1/4).
- An edge needs: the 2025 pick positive in 2026 with t >= 2, or many variants positive both years. Otherwise NO EDGE.
- Candidate (positive both years, not significant) -> frozen rule in research/forward_shadow (PROMOTE/DROP at 30).

## 4. Save and report
- `research/<name>_<yyyymmdd>/` with the script (paths relative to `__file__`), results.txt, README (rule, setup,
  result, decision). Branch, PR via `gh api`, merge (standing authorization). Update spx-research findings.
- Reply to the owner in short Arabic: rule in one line, what was tested, the numbers, verdict, "no alert" if none.
- Gemini reviews: verify each point against the code before acting; fix real bugs, rerun, update README; say plainly
  which points are wrong and why.
