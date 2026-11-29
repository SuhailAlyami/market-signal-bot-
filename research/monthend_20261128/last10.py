"""Last 10 minutes (15:50 -> 16:00 close) on month-end sessions vs other sessions. SPX Dukascopy 1m 2025-01..2026-11.
Move = close of the 15:59 bar minus open of the 15:50 bar (points). Also max excursion from 15:50 within the window."""
import gzip, csv, glob, os, sys, statistics as st
from datetime import datetime
from zoneinfo import ZoneInfo
NY = ZoneInfo('America/New_York'); P = sys.argv[1]
days = {}
for f in sorted(glob.glob(f'{P}/*.csv.gz')):
    b = {}
    for r in csv.DictReader(gzip.open(f, 'rt')):
        t = datetime.fromisoformat(r['timestamp']).astimezone(NY); m = t.hour*60+t.minute
        if 950 <= m < 960: b[m] = (float(r['Open']), float(r['High']), float(r['Low']), float(r['Close']))
    if 950 in b and 959 in b: days[os.path.basename(f)[:10]] = b
ds = sorted(days)
# month-end = last session of each month present; 2025-11-28 (half day, closes 13:00) has no 15:50 bar so it is missing
ltd = {ds[i] for i in range(len(ds)-1) if ds[i][:7] != ds[i+1][:7]}
def stats(sel, name):
    mv = [days[d][959][3]-days[d][950][0] for d in sel]
    exc = [max(max(x[1] for x in days[d].values())-days[d][950][0], days[d][950][0]-min(x[2] for x in days[d].values())) for d in sel]
    print(f'{name:9s} n={len(mv):3d} mean|move| {st.mean(abs(x) for x in mv):5.1f}  median {st.median(abs(x) for x in mv):4.1f}  '
          + '  '.join(f'|move|>={k}: {100*sum(abs(x) >= k for x in mv)/len(mv):3.0f}%' for k in (10, 15, 20, 30)) + f'  up {100*sum(x > 0 for x in mv)/len(mv):.0f}%')
stats([d for d in ds if d in ltd], 'month-end'); stats([d for d in ds if d not in ltd], 'other')
for d in sorted(ltd): print(' ', d, f'{days[d][959][3]-days[d][950][0]:+6.1f}')
