"""Can the direction of the last 10 minutes (15:50 -> 16:00) be called at 15:50? SPX Dukascopy 1m 2025-26. Fixed predictors:
P1 momentum 15:20->15:50 | P2 momentum 15:00->15:50 | P3 day so far (09:30 open -> 15:50) | P4 last 5 min 15:45->15:50
P5 month-to-date (month's first open -> 15:50), rebalancing = OPPOSITE sign | each also reversed (fade).
Hit = predicted sign equals sign of the 15:50->16:00 move. Reported for all days and month-end days; 2025 vs 2026."""
import gzip, csv, glob, os, sys
from datetime import datetime
from zoneinfo import ZoneInfo
NY = ZoneInfo('America/New_York'); P = sys.argv[1]
days = {}
for f in sorted(glob.glob(f'{P}/*.csv.gz')):
    b = {}
    for r in csv.DictReader(gzip.open(f, 'rt')):
        t = datetime.fromisoformat(r['timestamp']).astimezone(NY); b[t.hour*60+t.minute] = (float(r['Open']), float(r['Close']))
    if all(k in b for k in (570, 900, 920, 945, 950, 959)): days[os.path.basename(f)[:10]] = b
ds = sorted(days); ltd = {ds[i] for i in range(len(ds)-1) if ds[i][:7] != ds[i+1][:7]}
first = {}
for d in ds: first.setdefault(d[:7], days[d][570][0])
rows = []
for d in ds:
    b = days[d]; p50 = b[950][0]; y = b[959][1] - p50
    if y == 0: continue
    rows.append(dict(d=d, y=y, me=d in ltd, P1=p50-b[920][0], P2=p50-b[900][0], P3=p50-b[570][0], P4=p50-b[945][0], P5=-(p50-first[d[:7]])))
def hit(xs, k, s):
    v = [r for r in xs if r[k] != 0]
    return f"{sum((s*r[k] > 0) == (r['y'] > 0) for r in v)}/{len(v)} = {100*sum((s*r[k] > 0) == (r['y'] > 0) for r in v)/max(1,len(v)):.0f}%"
print('base: last 10 min up on', f"{100*sum(r['y'] > 0 for r in rows)/len(rows):.0f}% of {len(rows)} days")
for k, name in (('P1', '15:20->15:50'), ('P2', '15:00->15:50'), ('P3', 'day so far'), ('P4', '15:45->15:50'), ('P5', 'against month (rebal.)')):
    for s, lab in ((1, 'follow'), (-1, 'fade')):
        print(f"{name:22s} {lab:6s} | 2025 {hit([r for r in rows if r['d'] < '2026'], k, s):16s} | 2026 {hit([r for r in rows if r['d'] >= '2026'], k, s):16s} | month-end {hit([r for r in rows if r['me']], k, s)}")
import statistics as st
print('--- points captured (15:50 -> close), sign = rule, cost 0.5 pt')
for name, sel, k in (('fade day, all 2025', lambda r: r['d'] < '2026', 'P3'), ('fade day, all 2026', lambda r: r['d'] >= '2026', 'P3'),
                     ('fade day, month-end', lambda r: r['me'], 'P3'), ('against month, month-end', lambda r: r['me'], 'P5')):
    s = -1 if k == 'P3' else 1
    v = [s*(1 if r[k] > 0 else -1)*r['y'] - 0.5 for r in rows if sel(r) and r[k] != 0]
    print(f'{name:26s} n={len(v):3d} avg {st.mean(v):+5.2f} pts  total {sum(v):+6.0f}  wins>=10pts {sum(x >= 10 for x in v)}  losses<=-10pts {sum(x <= -10 for x in v)}')
print('month-end detail (MTD at 15:50 -> predicted, actual last 10 min):')
for r in rows:
    if r['me']: print(' ', r['d'], 'month', 'down' if r['P5'] > 0 else 'up  ', '-> predict', 'UP  ' if r['P5'] > 0 else 'DOWN', f"actual {r['y']:+6.1f}", 'OK' if (r['P5'] > 0) == (r['y'] > 0) else 'x')
