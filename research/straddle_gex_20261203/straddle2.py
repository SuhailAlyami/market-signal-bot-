"""Same as straddle.py but SPX from Yahoo ^GSPC 1h (10:30 = close of the 09:30 bar; close = last bar of the day),
2024-12..2026-12, so the sample covers all GEX-low days available with VIX1D 1h. k from one IBKR observation."""
import json, csv, sys, math, statistics as st
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
NY = ZoneInfo('America/New_York'); S = sys.argv[1]; K = 31.2/(7376.5*0.1205)
def bars(p):
    r = json.load(open(p))['chart']['result'][0]; q = r['indicators']['quote'][0]; out = {}
    for i, t in enumerate(r['timestamp']):
        d = datetime.fromtimestamp(t, timezone.utc).astimezone(NY)
        if q['close'][i]: out.setdefault(d.date().isoformat(), []).append((d.hour*60+d.minute, q['close'][i]))
    return out
spx, v1 = bars(f'{S}/data/gspc_1h.json'), bars(f'{S}/data/vix1d_1h.json')
gex = {x['date']: float(x['gex']) for x in csv.DictReader(open(f'{S}/data/DIX.csv'))}; gd = sorted(gex)
rows = []
for d, b in spx.items():
    b = dict(b); v = dict(v1.get(d, []))
    if 570 not in b or 570 not in v or d >= '2026-12-03': continue
    s = b[570]; c = b[max(b)]
    if max(b) < 900: continue
    pg = [x for x in gd if x < d]
    if not pg: continue
    price = K*s*v[570]/100; rows.append(dict(d=d, pnl=abs(c-s)-price-1.0, ratio=abs(c-s)/price, g=gex[pg[-1]]))
print('sessions', len(rows), min(r['d'] for r in rows), max(r['d'] for r in rows))
def rep(lab, xs):
    for y in ('2024', '2025', '2026'):
        v = [r for r in xs if r['d'].startswith(y)]
        if len(v) < 3: continue
        p = [r['pnl'] for r in v]; m = st.mean(p); se = st.pstdev(p)/math.sqrt(len(p))
        print(f'{lab:12s} {y} n={len(v):3d} avg {m:+6.1f} CI[{m-1.96*se:+6.1f},{m+1.96*se:+6.1f}] win {100*sum(x > 0 for x in p)/len(p):3.0f}%')
rep('all', rows); rep('GEX<0', [r for r in rows if r['g'] < 0]); rep('GEX low', [r for r in rows if 0 <= r['g'] < 1.56e9])
rep('GEX<1.56e9', [r for r in rows if r['g'] < 1.56e9]); rep('GEX mid', [r for r in rows if 1.56e9 <= r['g'] < 2.71e9]); rep('GEX high', [r for r in rows if r['g'] >= 2.71e9])
