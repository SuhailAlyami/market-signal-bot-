"""Does dealer gamma (GEX) predict SPX explosion days / range, beyond what VIX already says? Pre-registered 2026-12-01.
Data: SqueezeMetrics DIX.csv (daily GEX, free public file), Yahoo ^GSPC/^VIX daily. GEX of the PRIOR session only.
Targets (today): A explosion |C-O| >= 0.75 m ; B range (H-L)/m ; m = prev_close*VIX_prev/100/sqrt(252).
Tests: 1) rates by GEX tercile (terciles fixed on 2011-2018, measured on 2019-2026);
2) zero-gamma rule: GEX < 0 vs > 0; 3) within VIX terciles (does GEX add to VIX?);
4) walk-forward logistic AUC for A: [VIX, VIX chg, gap] vs + [GEX rank] (each test year fit on earlier years)."""
import csv, io, json, math, statistics as st, sys, urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
NY = ZoneInfo('America/New_York')
def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=60).read()
gex = {r['date']: float(r['gex']) for r in csv.DictReader(io.StringIO(get('https://squeezemetrics.com/monitor/static/DIX.csv').decode()))}
def yahoo(sym, need=('open', 'high', 'low', 'close')):
    """Daily bars keyed by NY session date. Yahoo stamps daily index bars at the 09:30 NY open; a bar stamped at
    00:00 UTC (seen for some symbols) is keyed by its UTC date so it is never shifted to the previous day."""
    r = json.loads(get(f'https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=1d&period1=1262304000&period2=1800000000'))['chart']['result'][0]
    q = r['indicators']['quote'][0]
    out = {}
    for i, t in enumerate(r['timestamp']):
        if None in (q[k][i] for k in need):
            continue
        u = datetime.fromtimestamp(t, timezone.utc)
        d = (u.date() if (u.hour, u.minute) == (0, 0) else u.astimezone(NY).date()).isoformat()
        out[d] = tuple(q[k][i] for k in ('open', 'high', 'low', 'close'))
    return out
spx, vix = yahoo('%5EGSPC'), {d: v[3] for d, v in yahoo('%5EVIX', need=('close',)).items()}   # VIX: close only
days = [d for d in sorted(spx) if d in vix]
rows = []
for i in range(2, len(days)):
    d, p, pp = days[i], days[i-1], days[i-2]
    if p not in gex: continue
    o, h, l, c = spx[d]; pc = spx[p][3]
    if abs(o-pc) < 1e-6: continue
    m = pc*vix[p]/100/math.sqrt(252)
    rows.append(dict(d=d, gex=gex[p], vix=vix[p], vchg=vix[p]/vix[pp]-1, gap=abs(o-pc)/m, A=abs(c-o) >= .75*m, B=(h-l)/m))
print('rows', len(rows), rows[0]['d'], rows[-1]['d'])
tr = [r for r in rows if r['d'] < '2019']; te = [r for r in rows if r['d'] >= '2019']
g = sorted(r['gex'] for r in tr); c1, c2 = g[len(g)//3], g[2*len(g)//3]
print(f'GEX tercile cuts (2011-2018): {c1:.3g} / {c2:.3g}')
def rate(xs): return f"n={len(xs):4d} explosion {100*sum(r['A'] for r in xs)/max(1,len(xs)):3.0f}% | median range {st.median([r['B'] for r in xs]) if xs else 0:.2f} m"
for name, xs in (('train 2011-18', tr), ('test 2019-26', te)):
    print(name)
    for lab, f in (('GEX low', lambda r: r['gex'] < c1), ('GEX mid', lambda r: c1 <= r['gex'] < c2), ('GEX high', lambda r: r['gex'] >= c2),
                   ('GEX < 0', lambda r: r['gex'] < 0), ('GEX > 0', lambda r: r['gex'] >= 0)):
        print(f'   {lab:9s} {rate([r for r in xs if f(r)])}')
print('within VIX terciles (test 2019-26): explosion rate by GEX low / high tercile')
v = sorted(r['vix'] for r in tr); v1, v2 = v[len(v)//3], v[2*len(v)//3]
for lab, f in (('VIX low', lambda r: r['vix'] < v1), ('VIX mid', lambda r: v1 <= r['vix'] < v2), ('VIX high', lambda r: r['vix'] >= v2)):
    xs = [r for r in te if f(r)]
    print(f'   {lab:8s} GEX low: {rate([r for r in xs if r["gex"] < c1])} || GEX high: {rate([r for r in xs if r["gex"] >= c2])}')
try:
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    yr = np.array([int(r['d'][:4]) for r in rows]); y = np.array([r['A'] for r in rows])
    base = np.array([[r['vix'], r['vchg'], r['gap']] for r in rows])
    allx = np.c_[base, [r['gex'] for r in rows]]
    for name, X in (('VIX+chg+gap', base), ('+ GEX', allx)):
        p = np.full(len(y), np.nan)
        for Y in range(2019, yr.max()+1):
            a, b = yr < Y, yr == Y
            mu, sd = X[a].mean(0), X[a].std(0)+1e-12
            p[b] = LogisticRegression(max_iter=2000).fit((X[a]-mu)/sd, y[a]).predict_proba((X[b]-mu)/sd)[:, 1]
        t = yr >= 2019
        print(f'walk-forward AUC 2019-26 {name:12s}: {roc_auc_score(y[t], p[t]):.3f}')
except ImportError:
    print('sklearn missing: AUC skipped')
