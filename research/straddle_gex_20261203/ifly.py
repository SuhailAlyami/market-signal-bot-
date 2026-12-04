"""Short iron butterfly at 10:30 NY (sell ATM straddle, buy wings +-W), held to the close, by prior-day GEX tier.
ATM straddle = K*S*VIX1D/100 (K from real IBKR quotes); wings priced Black-Scholes with the same s=sigma*sqrt(T)
(flat vol) and a skew penalty: put wing x1.3, call wing x1.0 (real put wings are dearer). Cost 1.0 pt per fly."""
import json, csv, sys, math, statistics as st
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York'); S=sys.argv[1]; K=float(sys.argv[2]) if len(sys.argv)>2 else 0.0367
N=lambda x: 0.5*(1+math.erf(x/math.sqrt(2)))
def bs_call(S0,X,s):  # zero rate, s = sigma*sqrt(T)
    d1=(math.log(S0/X)+s*s/2)/s; return S0*N(d1)-X*N(d1-s)
def bs_put(S0,X,s): return bs_call(S0,X,s)-S0+X
def bars(p):
    r=json.load(open(p))['chart']['result'][0]; q=r['indicators']['quote'][0]; out={}
    for i,t in enumerate(r['timestamp']):
        d=datetime.fromtimestamp(t,timezone.utc).astimezone(NY)
        if q['close'][i]: out.setdefault(d.date().isoformat(),{})[d.hour*60+d.minute]=q['close'][i]
    return out
spx,v1=bars(f'{S}/data/gspc_1h.json'),bars(f'{S}/data/vix1d_1h.json')
gex={x['date']:float(x['gex']) for x in csv.DictReader(open(f'{S}/data/DIX.csv'))}; gd=sorted(gex)
rows=[]
for d,b in spx.items():
    v=v1.get(d,{})
    if 570 not in b or 570 not in v or max(b)<930 or d>='2026-12-05': continue
    pg=[x for x in gd if x<d]
    if not pg: continue
    s0=b[570]; c=b[max(b)]; strad=K*s0*v[570]/100; s=strad/s0/0.7979
    rows.append((d,gex[pg[-1]],s0,c,strad,s))
def tier(g): return 'neg' if g<0 else 'low' if g<1.56e9 else 'mid' if g<2.71e9 else 'high'
for W in (10,15,20,30,40,60):
  for tr in ('high','all'):
    out=[]
    for y in ('2024','2025','2026'):
      p=[]
      for d,g,s0,c,strad,s in rows:
        if not d.startswith(y) or (tr!='all' and tier(g)!=tr): continue
        wing=1.3*bs_put(s0,s0-W,s)+bs_call(s0,s0+W,s)
        p.append(strad-wing-min(abs(c-s0),W)-1.0)
      m=st.mean(p); se=st.pstdev(p)/math.sqrt(len(p))
      out.append(f'{y} n={len(p)} {m:+5.2f}[{m-1.96*se:+5.2f},{m+1.96*se:+5.2f}] w{100*sum(x>0 for x in p)/len(p):.0f}% risk/fly {W}')
    print(f'W={W:2d} {tr:4s}', ' | '.join(out))
