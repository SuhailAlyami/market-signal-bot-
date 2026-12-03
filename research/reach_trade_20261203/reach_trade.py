"""Reach levels as trades on SPX (pre-registered 2026-12-03). Dukascopy US500 1m 2025-01..2026-11-10, VIX prev close.
m = prev_close*VIX_prev/100/sqrt(252). Entry at the 09:30 open O. Direction rules:
 D1 gap: sign(O - prev_close) ; D2 always long ; D0 random (baseline, seed 7, averaged 50 draws).
Exits (fixed grid, all reported; nothing chosen on 2026): target T in {0.1, 0.25} m, stop S in {0.1, 0.25, 0.5} m,
first touch on 1m bars (same bar both -> stop), else close at 15:59. Cost 0.5 pt per trade.
Reported per year: win rate, avg points, total."""
import gzip, csv, glob, os, sys, math, json, random, statistics as st
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
NY = ZoneInfo('America/New_York'); S = sys.argv[1]
r = json.load(open(f'{S}/data/long_%5EVIX.json'))['chart']['result'][0]; q = r['indicators']['quote'][0]
vix = {datetime.fromtimestamp(t, timezone.utc).astimezone(NY).date().isoformat(): q['close'][i] for i, t in enumerate(r['timestamp']) if q['close'][i]}
days = []
for f in sorted(glob.glob(f'{S}/duka/data/archive/dukascopy/spx_history/GSPC/*.csv.gz')):
    b = []
    for x in csv.DictReader(gzip.open(f, 'rt')):
        t = datetime.fromisoformat(x['timestamp']).astimezone(NY); mm = t.hour*60+t.minute
        if 570 <= mm < 960: b.append((mm, float(x['Open']), float(x['High']), float(x['Low']), float(x['Close'])))
    if len(b) > 350 and b[0][0] == 570: days.append((os.path.basename(f)[:10], b))
dv = sorted(vix)
def run(day, b, pc, d, T, Sx):
    prev = [x for x in dv if x < day]
    m = pc*vix[prev[-1]]/100/math.sqrt(252); o = b[0][1]
    tg, sp = o + d*T*m, o - d*Sx*m
    for mm, op, h, l, c in b:
        hit_s = (l <= sp) if d > 0 else (h >= sp); hit_t = (h >= tg) if d > 0 else (l <= tg)
        if hit_s: return -Sx*m - 0.5
        if hit_t: return T*m - 0.5
    return d*(b[-1][4]-o) - 0.5
rows = []
for (d0, b0), (d1, b1) in zip(days, days[1:]):
    pc = b0[-1][4]; gap = b1[0][1]-pc
    if abs(gap) < 1e-9: continue
    rows.append((d1, b1, pc, 1 if gap > 0 else -1))
print('sessions', len(rows))
rng = random.Random(7)
for T in (0.1, 0.25):
    for Sx in (0.1, 0.25, 0.5):
        out = []
        for name, dirf in (('gap', lambda r: r[3]), ('long', lambda r: 1)):
            for yr in ('2025', '2026'):
                v = [run(r[0], r[1], r[2], dirf(r), T, Sx) for r in rows if r[0].startswith(yr)]
                out.append(f"{name}{yr[2:]} {100*sum(x > 0 for x in v)/len(v):3.0f}% {st.mean(v):+5.1f}")
        for yr in ('2025', '2026'):
            sel = [r for r in rows if r[0].startswith(yr)]
            means = [st.mean(run(r[0], r[1], r[2], rng.choice((1, -1)), T, Sx) for r in sel) for _ in range(20)]
            out.append(f"rand{yr[2:]} {st.mean(means):+5.1f}")
        print(f"T{T} S{Sx}: " + ' | '.join(out))
