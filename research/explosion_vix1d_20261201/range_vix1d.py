"""Which predicts the rest-of-day range (10:30 -> 16:00 high-low) better: VIX (prior close) or VIX1D at 10:30?
Plus: range so far (09:30-10:30). SPX Dukascopy 1m 2025-26. Metric: correlation of logs, and hit rate of a
'+/- k * forecast' band containing the close."""
import json, gzip, csv, glob, os, sys, math, statistics as st
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
NY = ZoneInfo('America/New_York'); S = sys.argv[1]
def series(path, hour, minute, field='close'):
    r = json.load(open(path))['chart']['result'][0]; q = r['indicators']['quote'][0]; out = {}
    for i, t in enumerate(r['timestamp']):
        d = datetime.fromtimestamp(t, timezone.utc).astimezone(NY)
        if (hour is None or (d.hour, d.minute) == (hour, minute)) and q[field][i]: out[d.date().isoformat()] = q[field][i]
    return out
v1d = series(f'{S}/data/vix1d_1h.json', 9, 30)          # value at 10:30 (close of the 09:30 bar)
vix = series(f'{S}/data/long_%5EVIX.json', None, None)
dv = sorted(vix)
rows = []
for f in sorted(glob.glob(f'{S}/duka/data/archive/dukascopy/spx_history/GSPC/*.csv.gz')):
    d = os.path.basename(f)[:10]
    if d not in v1d: continue
    prev = [x for x in dv if x < d]
    if not prev: continue
    b = {}
    for r in csv.DictReader(gzip.open(f, 'rt')):
        t = datetime.fromisoformat(r['timestamp']).astimezone(NY); b[t.hour*60+t.minute] = (float(r['High']), float(r['Low']), float(r['Close']))
    if 629 not in b or 959 not in b: continue
    first = [b[m] for m in range(570, 630) if m in b]; rest = [b[m] for m in range(630, 960) if m in b]
    s = b[629][2]
    rows.append(dict(d=d, real=max(x[0] for x in rest)-min(x[1] for x in rest), r1=max(x[0] for x in first)-min(x[1] for x in first),
                     vix=s*vix[prev[-1]]/100/math.sqrt(252), v1d=s*v1d[d]/100/math.sqrt(252)))
print('n', len(rows))
def corr(a, b):
    la, lb = [math.log(x) for x in a], [math.log(x) for x in b]; ma, mb = st.mean(la), st.mean(lb)
    return sum((x-ma)*(y-mb) for x, y in zip(la, lb))/math.sqrt(sum((x-ma)**2 for x in la)*sum((y-mb)**2 for y in lb))
real = [r['real'] for r in rows]
for k in ('vix', 'v1d', 'r1'):
    print(f'{k:4s} log-corr with rest-of-day range: {corr([r[k] for r in rows], real):.3f}')
# --- first-hour levels: extension beyond the first-hour high/low in units of each forecast. Train 2025, test 2026.
def ext(rows_, unit):
    out = []
    for r in rows_:
        out.append(r)
    return out
for r, f in zip(rows, sorted(glob.glob(f'{S}/duka/data/archive/dukascopy/spx_history/GSPC/*.csv.gz'))):
    pass
# recompute day extremes after the first hour
day = {}
for f in sorted(glob.glob(f'{S}/duka/data/archive/dukascopy/spx_history/GSPC/*.csv.gz')):
    d = os.path.basename(f)[:10]
    b = {}
    for x in csv.DictReader(gzip.open(f, 'rt')):
        t = datetime.fromisoformat(x['timestamp']).astimezone(NY); b[t.hour*60+t.minute] = (float(x['High']), float(x['Low']), float(x['Close']))
    if 629 in b and 959 in b:
        f1 = [b[m] for m in range(570, 630) if m in b]; rs = [b[m] for m in range(630, 960) if m in b]
        day[d] = dict(h1=max(x[0] for x in f1), l1=min(x[1] for x in f1), hi=max(x[0] for x in rs), lo=min(x[1] for x in rs), c=b[959][2], p=b[629][2])
def q(xs, p): xs = sorted(xs); return xs[int(p*(len(xs)-1))]
for unit in ('vix', 'v1d'):
    tr = [r for r in rows if r['d'] < '2026']; te = [r for r in rows if r['d'] >= '2026']
    up = lambda r: max(0, day[r['d']]['hi']-day[r['d']]['h1'])/r[unit]; dn = lambda r: max(0, day[r['d']]['l1']-day[r['d']]['lo'])/r[unit]
    qu = [q([up(r) for r in tr], p) for p in (.7, .9)]; qd = [q([dn(r) for r in tr], p) for p in (.7, .9)]
    cov = lambda f, qq: 100*sum(f(r) <= qq for r in te)/len(te)
    wid = st.mean((qu[1]+qd[1])*r[unit] for r in te)
    big = [abs(day[r['d']]['c']-day[r['d']]['p']) for r in te]
    print(f"{unit}: test coverage up q70/q90 {cov(up,qu[0]):.0f}/{cov(up,qu[1]):.0f}%  down {cov(dn,qd[0]):.0f}/{cov(dn,qd[1]):.0f}%  | mean q90 band width {wid:.0f} pts")
# big rest-of-day move (|close - 10:30| >= 25 pts): rank by forecast, top third vs bottom third (test 2026)
te = [r for r in rows if r['d'] >= '2026']
for unit in ('vix', 'v1d'):
    srt = sorted(te, key=lambda r: r[unit]); n3 = len(srt)//3
    rate = lambda xs: 100*sum(abs(day[r['d']]['c']-day[r['d']]['p']) >= 25 for r in xs)/len(xs)
    print(f"{unit}: P(|close-10:30|>=25 pts) low third {rate(srt[:n3]):.0f}% | mid {rate(srt[n3:2*n3]):.0f}% | high third {rate(srt[2*n3:]):.0f}%")
print('--- VIX1D(10:30) level terciles fixed on 2025, rates measured on 2026 (rest-of-day move from the 10:30 price)')
tr = [r for r in rows if r['d'] < '2026']; te = [r for r in rows if r['d'] >= '2026']
lv = sorted(v1d[r['d']] for r in tr); c1, c2 = lv[len(lv)//3], lv[2*len(lv)//3]
print('cuts', round(c1, 2), round(c2, 2))
for name, sel in (('low', lambda x: x < c1), ('mid', lambda x: c1 <= x < c2), ('high', lambda x: x >= c2)):
    for setn, xs in (('train', tr), ('test', te)):
        g = [r for r in xs if sel(v1d[r['d']])]
        mv = [abs(day[r['d']]['c']-day[r['d']]['p']) for r in g]; rg = [r['real'] for r in g]
        print(f"{name:4s} {setn:5s} n={len(g):3d} P(move>=25) {100*sum(x >= 25 for x in mv)/len(g):3.0f}% P(>=50) {100*sum(x >= 50 for x in mv)/len(g):3.0f}% median rest range {st.median(rg):.0f} pts")
