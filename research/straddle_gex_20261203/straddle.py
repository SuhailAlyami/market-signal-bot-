"""0DTE ATM straddle bought at 10:30 NY, held to the close. Price = K_CAL * S * VIX1D(10:30)/100, K_CAL calibrated on one
real IBKR observation (2026-12-03: SPXW 7375 C+P = 31.2 at SPX 7376.5, VIX1D 12.05 -> k = 0.0351). Payoff |close - S|.
Spread cost 1.0 pt (assumed). Report by VIX1D tercile (cuts fixed on 2025) and prior-day GEX tier, 2025 vs 2026."""
import json, gzip, csv, glob, os, sys, math, statistics as st
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
NY = ZoneInfo('America/New_York'); S = sys.argv[1]; K = 31.2/(7376.5*0.1205)
r = json.load(open(f'{S}/data/vix1d_1h.json'))['chart']['result'][0]; q = r['indicators']['quote'][0]
v1d = {}
for i, t in enumerate(r['timestamp']):
    d = datetime.fromtimestamp(t, timezone.utc).astimezone(NY)
    if d.hour == 9 and d.minute == 30 and q['close'][i]: v1d[d.date().isoformat()] = q['close'][i]
gex = {x['date']: float(x['gex']) for x in csv.DictReader(open(f'{S}/data/DIX.csv'))}
gd = sorted(gex)
rows = []
for f in sorted(glob.glob(f'{S}/duka/data/archive/dukascopy/spx_history/GSPC/*.csv.gz')):
    day = os.path.basename(f)[:10]
    if day not in v1d: continue
    b = {}
    for x in csv.DictReader(gzip.open(f, 'rt')):
        t = datetime.fromisoformat(x['timestamp']).astimezone(NY); b[t.hour*60+t.minute] = float(x['Close'])
    if 629 not in b or 959 not in b: continue
    s = b[629]; price = K*s*v1d[day]/100; pay = abs(b[959]-s)
    pg = [x for x in gd if x < day]; g = gex[pg[-1]] if pg else None
    rows.append(dict(d=day, v=v1d[day], pnl=pay-price-1.0, ratio=pay/price, g=g))
tr = sorted(r['v'] for r in rows if r['d'] < '2026'); c1, c2 = tr[len(tr)//3], tr[2*len(tr)//3]
def rep(lab, xs):
    for y in ('2025', '2026'):
        v = [r for r in xs if r['d'].startswith(y)]
        if not v: continue
        p = [r['pnl'] for r in v]; m = st.mean(p); se = st.pstdev(p)/math.sqrt(len(p))
        print(f'{lab:22s} {y} n={len(v):3d} avg P&L {m:+5.1f} pts CI[{m-1.96*se:+5.1f},{m+1.96*se:+5.1f}] win {100*sum(x > 0 for x in p)/len(p):3.0f}% median payoff/price {st.median(r["ratio"] for r in v):.2f}')
print('k =', round(K, 4), '| VIX1D cuts', c1, c2)
rep('all', rows)
rep('VIX1D low', [r for r in rows if r['v'] < c1]); rep('VIX1D mid', [r for r in rows if c1 <= r['v'] < c2]); rep('VIX1D high', [r for r in rows if r['v'] >= c2])
rep('GEX low/neg (<1.56e9)', [r for r in rows if r['g'] is not None and r['g'] < 1.56e9]); rep('GEX high (>=2.71e9)', [r for r in rows if r['g'] is not None and r['g'] >= 2.71e9])
