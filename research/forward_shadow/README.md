# Forward shadow test (frozen 2026-12-05)

Three rules that were positive in 2026 but not proven (they lost or were flat in 2025) are frozen in `rules.py` (plus EXPVIX, added 2026-12-06: acceleration breakout with VIX against it, modelled 0DTE option, R = return on
premium, research/explosion_detect_20261206; and LRUN, added 2026-12-05: positive in both years but
only 1 of 48 variants tried, see research/liquidity_run_20261205) and
tested only on sessions collected after 2026-12-04 (`data/spx-collection`, Yahoo delayed bars, research only).
Daily by `.github/workflows/forward_shadow.yml` (read-only; summary table in the run page, JSON artifact).
Verdict per rule, fixed in advance: PROMOTE when >= 30 forward trades and the 95% CI lower bound of avg R > 0;
DROP when >= 30 trades otherwise. No parameter changes; a change restarts the count.
Check on 2026-11-11..12-03 (already untouched by the research data, which ended 11-10): ENGULF n=5 +0.79R,
FVG50 n=6 +1.63R, ASIA4H n=7 -0.26R (too few to judge). Local: `python run.py <data checkout> [--since DATE]`.

Evaluation amendment (2026-12-18): the original summary could PROMOTE on
gross R although underlying `points` subtract only 0.5 point and EXPVIX models
only 0.6 point of spread. `run.summary` now reports that legacy verdict
separately and cannot promote on it. Promotion requires trades dated
2026-12-18 or later, at least 30 trades across at least 10 sessions, and a
session-cluster bootstrap lower bound above zero after an additional
1.0-point cost stress. Earlier trades remain legacy evidence only.

Parallel real-quote protocol: `protocol_expvix_real.json` and
`expvix_real.py` freeze EXPVIX scoring with observed SPXW ask entry / bid exit,
first signal per 30 minutes, maximum three per session, fresh uncrossed
quotes, mandatory 1-point stress, precision/recall/lead/false-alarms, and a
single promotion look at n>=150 across >=100 sessions. It is shadow-only and
does not alter the frozen model-priced rules.
