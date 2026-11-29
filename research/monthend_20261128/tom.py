"""Turn-of-month (TOM) on SPX, pre-registered. Window = buy at the close of the 2nd-to-last session of a month, sell at the
close of the 3rd session of the next month (4 sessions: last day + first 3). Compare with all other sessions.
Discovery 1990-2009, test 2010-2026. Yahoo daily ^GSPC closes (price only, no dividends)."""
import json, sys, math, statistics as st
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
NY = ZoneInfo('America/New_York')
r = json.load(open(sys.argv[1]))['chart']['result'][0]; q = r['indicators']['quote'][0]
c = {datetime.fromtimestamp(t, timezone.utc).astimezone(NY).date().isoformat(): q['close'][i] for i, t in enumerate(r['timestamp']) if q['close'][i]}
d = sorted(x for x in c if x < '2026-11-28')
ret = {d[i]: c[d[i]]/c[d[i-1]]-1 for i in range(1, len(d))}
ltd = [i for i in range(len(d)-1) if d[i][:7] != d[i+1][:7]]
tom_days = set()
trades = []
for i in ltd:
    if i-1 < 0 or i+3 >= len(d): continue
    w = d[i:i+4]; tom_days |= set(w)
    trades.append((d[i], c[d[i+3]]/c[d[i-1]]-1))
for lo, hi in (('1990', '2009'), ('2010', '2026'), ('2018', '2026')):
    T = [x for y, x in trades if lo <= y[:4] <= hi]
    inside = [ret[x] for x in ret if lo <= x[:4] <= hi and x in tom_days]
    outside = [ret[x] for x in ret if lo <= x[:4] <= hi and x not in tom_days]
    tot_in = math.prod(1+x for x in inside)-1; tot_out = math.prod(1+x for x in outside)-1
    m = st.mean(T); se = st.pstdev(T)/math.sqrt(len(T))
    print(f'{lo}-{hi}: TOM trades n={len(T)} win {100*sum(x > 0 for x in T)/len(T):.0f}% avg {100*m:+.2f}% CI [{100*(m-1.96*se):+.2f},{100*(m+1.96*se):+.2f}] worst {100*min(T):+.1f}%')
    print(f'      per-day mean: TOM {100*st.mean(inside):+.3f}% vs other {100*st.mean(outside):+.3f}% | compounded: TOM days {100*tot_in:+.0f}% ({len(inside)} days) vs other {100*tot_out:+.0f}% ({len(outside)} days)')
print('last 12:', [(y, round(100*x, 2)) for y, x in trades[-12:]])
