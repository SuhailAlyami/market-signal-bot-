# Frozen protocol — detector round 8 (written before any round-8 calculation)

Date frozen: 2026-12-18, before first eligible forward collect (09:55 NY).
Hypothesis H10: change ONLY the earliest decision time from 10:00 NY
(mins>=600) to 10:30 NY (mins>=630) relative to frozen H4+H9
(microstructure, timing30 x direction, threshold q90=0.260555,
take +0.24%, stop -0.15%, 30m time exit/spacing).
Rationale in advance: the first 30 minutes carry opening-auction noise
and gap repricing that microstructure features may misread as explosion
precursors; skipping them may raise precision and net after costs.
Known risk: fewer signals, may miss genuine opening explosions (recall).
Evaluation: FORWARD ONLY on sessions after 2026-12-17; no calculation
on the consumed period (rounds 5-7 declared it exhausted). Same gate:
n>=100 signals across >=40 new sessions, precision>=35%, mean net>0 at
1pt and 2pt cost, session-bootstrap lower bound >0, recall audited.
Frozen shadow candidates H2+H6/H4+H6/H4+H7/H4+H9 untouched.
Status NOT_READY, orders disabled, no profit claim.
