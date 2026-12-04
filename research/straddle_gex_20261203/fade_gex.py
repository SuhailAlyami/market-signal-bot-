import gzip, csv, glob, os, sys, math, json, statistics as st
from datetime import datetime
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York'); S=sys.argv[1]
D=f'{S}/duka/data/archive/dukascopy/spx_history/GSPC'
gex={x['date']:float(x['gex']) for x in csv.DictReader(open(f'{S}/data/DIX.csv'))}; gd=sorted(gex)
vr=json.load(open(f'{S}/data/long_%5EVIX.json'))['chart']['result'][0]
from datetime import timezone
vix={datetime.fromtimestamp(t,timezone.utc).astimezone(NY).date().isoformat():c for t,c in zip(vr['timestamp'],vr['indicators']['quote'][0]['close']) if c}
vd=sorted(vix)
days={}
for f in sorted(glob.glob(D+'/*.csv.gz')):
    d=os.path.basename(f)[:10]; m={}
    for x in csv.DictReader(gzip.open(f,'rt')):
        t=datetime.fromisoformat(x['timestamp']).astimezone(NY); k=t.hour*60+t.minute
        if 570<=k<960: m[k]=(float(x['Open']),float(x['Close']))
    if 570 in m and 959 in m: days[d]=m
pc=None; rows=[]
for d in sorted(days):
    m=days[d]; pg=[x for x in gd if x<d]; pv=[x for x in vd if x<d]
    c=m[959][1]
    if pc and pg and pv:
        mu=pc*vix[pv[-1]]/100/math.sqrt(252)
        r=dict(d=d,g=gex[pg[-1]],mu=mu,o=m[570][0],c=c,m=m); rows.append(r)
    pc=c
print(len(rows), rows[0]['d'], rows[-1]['d'])
def tier(g): return 'neg' if g<0 else 'low' if g<1.56e9 else 'mid' if g<2.71e9 else 'high'
for T in (900,930,945):
  for tr in ('high','mid','low+neg'):
    for th in (0,0.25,0.5):
      out=[]
      for y in ('2025','2026'):
        v=[]
        for r in rows:
            if not r['d'].startswith(y): continue
            t=tier(r['g']); t='low+neg' if t in('low','neg') else t
            if t!=tr or T not in r['m']: continue
            p=r['m'][T][0]; mv=(p-r['o'])/r['mu']
            if abs(mv)<th: continue
            v.append(-math.copysign(1,mv)*(r['c']-p))   # fade
        if len(v)>=5:
            mm=st.mean(v); se=st.pstdev(v)/math.sqrt(len(v)); out.append(f'{y} n={len(v):3d} {mm:+5.1f}[{mm-1.96*se:+5.1f},{mm+1.96*se:+5.1f}] w{100*sum(x>0 for x in v)/len(v):.0f}%')
      print(f'T={T//60}:{T%60:02d} {tr:8s} |mv|>={th}: ', ' | '.join(out))
print('== pin to round strike')
for T in (900,930,945):
  for R in (25,50,100):
    for tr in ('high','other'):
      out=[]
      for y in ('2025','2026'):
        v=[]
        for r in rows:
            if not r['d'].startswith(y) or T not in r['m']: continue
            t='high' if tier(r['g'])=='high' else 'other'
            if t!=tr: continue
            p=r['m'][T][0]; k=round(p/R)*R
            if abs(p-k)<2: continue
            v.append(math.copysign(1,k-p)*(r['c']-p))
        mm=st.mean(v); se=st.pstdev(v)/math.sqrt(len(v)); out.append(f'{y} n={len(v):3d} {mm:+5.1f}[{mm-1.96*se:+5.1f},{mm+1.96*se:+5.1f}] w{100*sum(x>0 for x in v)/len(v):.0f}%')
      print(f'T={T//60}:{T%60:02d} R={R:3d} {tr:5s}: ', ' | '.join(out))
print('== gap continuation from 9:35/9:40 (tradeable price), Dukascopy')
for E in (575,580,600):
  for th in (0.3,0.6):
    for y in ('2025','2026'):
      for tr in ('high','other','all'):
        v=[]; prev=None
        for r in rows:
            if not r['d'].startswith(y) or E not in r['m']: continue
            t='high' if tier(r['g'])=='high' else 'other'
            if tr!='all' and t!=tr: continue
            pc=r['c_prev'] if 'c_prev' in r else None
        # compute with prev close
      pass
