# Frozen protocol — detector round 9 (written before any round-9 calculation)

Date frozen: 2026-12-18 (during that NY session; therefore H11 counting
starts only on sessions after 2026-12-18, so today's partial session
cannot tune or seed it).
Hypothesis H11: change ONLY signal spacing from 30 to 60 minutes
relative to frozen H4+H9 (microstructure, timing30 x direction,
threshold q90=0.260555, take +0.24%, stop -0.15%, 30m time exit,
decision window 10:00-15:00 NY).
Rationale in advance: 30-minute spacing can admit correlated repeats of
the same volatility episode, inflating false alarms and session
concentration and weakening the session-bootstrap lower bound; 60-minute
spacing should trade recall for independence and stability.
Known risk: fewer signals and slower arrival at n>=100; missed distinct
episodes within an hour.
Evaluation: FORWARD ONLY on sessions after 2026-12-18; no calculation
on the consumed period and no seeding from 2026-12-18. Same gate:
n>=100 signals across >=40 new sessions, precision>=35%, mean net>0 at
1pt and 2pt cost, session-bootstrap lower bound >0, recall audited.
Frozen shadow candidates H2+H6/H4+H6/H4+H7/H4+H9/H4+H10 untouched.
Status NOT_READY, orders disabled, no profit claim.
