import json, csv, sys, math, statistics as st
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York'); S=sys.argv[1]
def daily(p):
    r=json.load(open(p))['chart']['result'][0]; q=r['indicators']['quote'][0]; o={}
    for i,t in enumerate(r['timestamp']):
        if q['close'][i] and q['open'][i]: o[datetime.fromtimestamp(t,timezone.utc).astimezone(NY).date().isoformat()]=(q['open'][i],q['high'][i],q['low'][i],q['close'][i])
    return o
spx=daily(f'{S}/data/long_%5EGSPC.json'); vix=daily(f'{S}/data/long_%5EVIX.json')
gex={x['date']:float(x['gex']) for x in csv.DictReader(open(f'{S}/data/DIX.csv'))}
ds=sorted(spx); rows=[]
for a,b in zip(ds,ds[1:]):
    if a not in gex or a not in vix or b<'2011-06-01': continue
    pc=spx[a][3]; o,h,l,c=spx[b]
    if abs(o-pc)<0.01: continue   # bad/flat opens in old data
    mu=pc*vix[a][3]/100/math.sqrt(252); gap=(o-pc)/mu
    rows.append(dict(d=b,g=gex[a],gap=gap,oc=(c-o)/mu,ocp=c-o))
print(len(rows),rows[0]['d'],rows[-1]['d'])
def q(xs,p): xs=sorted(xs); return xs[int(p*(len(xs)-1))]
train=[r for r in rows if r['d']<'2021']; cuts=[q([r['g'] for r in train],p) for p in (0.25,0.5,0.75)]
print('train GEX quartile cuts',[f'{c/1e9:.2f}' for c in cuts])
def tier(g): return sum(g>=c for c in cuts)
for per,(lo,hi) in (('train 2011-20',('2011','2021')),('test 2021-23',('2021','2024')),('test 2024-26',('2024','2027'))):
  for tq in range(4):
    for th in (0.3,0.6):
      v=[-math.copysign(1,r['gap'])*r['oc'] for r in rows if lo<=r['d']<hi and tier(r['g'])==tq and abs(r['gap'])>=th]
      if len(v)<10: continue
      m=st.mean(v); se=st.pstdev(v)/math.sqrt(len(v))
      print(f'{per} GEXq{tq+1} |gap|>={th}m n={len(v):4d} fade {m:+.3f}m [{m-1.96*se:+.3f},{m+1.96*se:+.3f}] win {100*sum(x>0 for x in v)/len(v):.0f}%')
