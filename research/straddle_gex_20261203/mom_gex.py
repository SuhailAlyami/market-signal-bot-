import json, csv, sys, math, statistics as st
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York'); S=sys.argv[1]
r=json.load(open(f'{S}/data/gspc_1h.json'))['chart']['result'][0]; q=r['indicators']['quote'][0]
days={}
for i,t in enumerate(r['timestamp']):
    d=datetime.fromtimestamp(t,timezone.utc).astimezone(NY)
    if q['close'][i] and q['open'][i]: days.setdefault(d.date().isoformat(),{})[d.hour*60+d.minute]=(q['open'][i],q['close'][i])
gex={x['date']:float(x['gex']) for x in csv.DictReader(open(f'{S}/data/DIX.csv'))}; gd=sorted(gex)
rows=[]
for d,b in days.items():
    if 570 not in b or 930 not in b or d>='2026-12-04': continue
    pg=[x for x in gd if x<d]
    if not pg: continue
    o=b[570][0]; p1030=b[570][1]; p1530=b[930][0]; c=b[930][1]
    rows.append(dict(d=d,g=gex[pg[-1]],
      a=math.copysign(1,p1030-o)*(c-p1030),        # 10:30 momentum, hold to close
      b=math.copysign(1,p1530-o)*(c-p1530)))       # day move till 15:30 -> last 30 min
def tier(g): return 'neg' if g<0 else 'low' if g<1.56e9 else 'mid' if g<2.71e9 else 'high'
for key,lab in (('a','10:30 mom->close'),('b','open->15:30 mom->close')):
    print('==',lab)
    for tr in ('neg','low','mid','high'):
        for y in ('2024','2025','2026'):
            v=[x[key] for x in rows if x['d'].startswith(y) and tier(x['g'])==tr]
            if len(v)<5: continue
            m=st.mean(v); se=st.pstdev(v)/math.sqrt(len(v))
            print(f'{tr:5s} {y} n={len(v):3d} avg {m:+6.1f} CI[{m-1.96*se:+6.1f},{m+1.96*se:+6.1f}] win {100*sum(x>0 for x in v)/len(v):3.0f}%')
