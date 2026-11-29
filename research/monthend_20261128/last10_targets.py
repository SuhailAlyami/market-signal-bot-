"""Month-end 15:50->16:00: how far does price go in the predicted direction (against the month)? Max favorable excursion
(MFE) from the 15:50 open within 15:50-15:59 using 1m highs/lows, and adverse excursion (MAE). SPX Dukascopy 1m 2025-26.
The 2025-11-26 stand-in (half day 11-28 missing) is excluded: 21 real month-ends."""
import gzip, csv, glob, os, sys
from datetime import datetime
from zoneinfo import ZoneInfo
NY = ZoneInfo('America/New_York'); P = sys.argv[1]
days = {}
for f in sorted(glob.glob(f'{P}/*.csv.gz')):
    b = {}
    for r in csv.DictReader(gzip.open(f, 'rt')):
        t = datetime.fromisoformat(r['timestamp']).astimezone(NY); m = t.hour*60+t.minute
        b[m] = tuple(float(r[k]) for k in ('Open', 'High', 'Low', 'Close'))
    if 570 in b and 950 in b and 959 in b: days[os.path.basename(f)[:10]] = b
ds = sorted(days); ltd = [ds[i] for i in range(len(ds)-1) if ds[i][:7] != ds[i+1][:7] and ds[i] != '2025-11-26']
first = {}
for d in ds: first.setdefault(d[:7], days[d][570][0])
mfe, mae, fin = [], [], []
for d in ltd:
    b = days[d]; p = b[950][0]; s = 1 if p < first[d[:7]] else -1
    w = [b[m] for m in range(950, 960) if m in b]
    fav = max(s*(x[1]-p) if s > 0 else s*(x[2]-p) for x in w); adv = max(-s*(x[2]-p) if s > 0 else -s*(x[1]-p) for x in w)
    mfe.append(fav); mae.append(max(0, adv)); fin.append(s*(b[959][3]-p))
print('n', len(ltd))
for k in (3, 5, 8, 10, 15, 20, 30):
    print(f'reached +{k:2d} pts in the predicted direction: {sum(x >= k for x in mfe)}/{len(mfe)} = {100*sum(x >= k for x in mfe)/len(mfe):.0f}%')
srt = sorted(mfe); print('MFE median', srt[len(srt)//2], 'sorted', [round(x, 1) for x in srt])
print('MAE (against) sorted', sorted(round(x, 1) for x in mae))
print('close-to-15:50 in predicted direction', sorted(round(x, 1) for x in fin))
