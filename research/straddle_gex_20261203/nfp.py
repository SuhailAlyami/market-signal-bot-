import json, csv, sys, math
from datetime import datetime, timezone, date
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York'); S=sys.argv[1]
def daily(p):
    r=json.load(open(p))['chart']['result'][0]; q=r['indicators']['quote'][0]; o={}
    for i,t in enumerate(r['timestamp']):
        if q['close'][i] and q['open'][i]: o[datetime.fromtimestamp(t,timezone.utc).astimezone(NY).date().isoformat()]=(q['open'][i],q['high'][i],q['low'][i],q['close'][i])
    return o
spx=daily(f'{S}/data/long_%5EGSPC.json'); vix=daily(f'{S}/data/long_%5EVIX.json')
gex={x['date']:float(x['gex']) for x in csv.DictReader(open(f'{S}/data/DIX.csv'))}
ds=sorted(spx); res={}
for a,b in zip(ds,ds[1:]):
    if a not in gex or a not in vix or b<'2012': continue
    pc=spx[a][3]; o,h,l,c=spx[b]; mu=pc*vix[a][3]/100/math.sqrt(252)
    d=date.fromisoformat(b); nfp=d.weekday()==4 and d.day<=7
    hi=gex[a]>=2.71e9
    big=abs(c-pc)>=0.75*mu         # close-to-close (opens in old Yahoo data are unreliable)
    rng=(h-l)>=1.5*mu
    for k in ((nfp,hi,b<"2019"),):
        res.setdefault(k,[]).append((big,rng))
for (nfp,hi,old),v in sorted(res.items()):
    print(('2012-18' if old else '2019-26'), f'NFP={nfp!s:5s} GEXhigh={hi!s:5s} n={len(v):4d} big {100*sum(x[0] for x in v)/len(v):.0f}%  range {100*sum(x[1] for x in v)/len(v):.0f}%')
