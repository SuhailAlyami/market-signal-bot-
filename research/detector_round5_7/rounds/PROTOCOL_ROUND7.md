# Frozen protocol — detector round 7 (written before any round-7 calculation)

Date frozen: 2026-12-18, before that day's NY session.
Hypothesis H9: change ONLY the stop from -0.12% to -0.15% relative to
H7 (H4 features, timing30 x direction, threshold q90, take +0.24%,
30m time exit/spacing). Rationale in advance: a wider stop may cut
whipsaw exits before the wider take is reached. Known risk: larger
loss per stopped trade. Evaluation, baselines, and gate identical to
rounds 2/4/5/6. Consumed period: a pass earns only a forward-shadow
candidacy decision. This is the last exit-parameter variant tested on
this consumed period; further tuning here would be data dredging, so
after H9 improvement continues only via forward shadow on new
sessions. Frozen shadow candidates untouched.
