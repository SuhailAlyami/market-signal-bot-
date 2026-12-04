"""Explosion day |C-O| >= 0.75 m (m = prevclose*VIX_prev/100/sqrt(252)). Pre-open features: log GEX tier, VIX1D/VIX at
prev close (term structure), jobs-Friday, |overnight gap| known at open (from ^GSPC open: stale-ish), weekday.
Logistic regression (numpy-free, gradient descent), train 2024-02..2025-12, test 2026. AUC vs GEX-only."""
import json, csv, sys, math
from datetime import datetime, timezone, date
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York'); S=sys.argv[1]
def daily(p):
    r=json.load(open(p))['chart']['result'][0]; q=r['indicators']['quote'][0]
    return {datetime.fromtimestamp(t,timezone.utc).astimezone(NY).date().isoformat():(q['open'][i],q['close'][i]) for i,t in enumerate(r['timestamp']) if q['close'][i] and q['open'][i]}
spx=daily(S+'/data/long_%5EGSPC.json'); vix=daily(S+'/data/long_%5EVIX.json')
r=json.load(open(S+'/data/vix1d_1h.json'))['chart']['result'][0]; v1d={}
for t,c in zip(r['timestamp'],r['indicators']['quote'][0]['close']):
    if c: v1d[datetime.fromtimestamp(t,timezone.utc).astimezone(NY).date().isoformat()]=c   # last bar = close
gex={x['date']:float(x['gex']) for x in csv.DictReader(open(S+'/data/DIX.csv'))}
ds=sorted(spx); X=[];Y=[];D=[]
for p,d in zip(ds,ds[1:]):
    if p not in vix or p not in v1d or p not in gex: continue
    pc=spx[p][1]; o,c=spx[d]; mu=pc*vix[p][1]/100/math.sqrt(252); dd=date.fromisoformat(d); g=gex[p]
    x=[1.0, 1.0 if g<1.56e9 else 0.0, 1.0 if g>=2.71e9 else 0.0, math.log(v1d[p]/vix[p][1]),
       1.0 if dd.weekday()==4 and dd.day<=7 else 0.0, abs(o-pc)/mu]
    X.append(x); Y.append(1 if abs(c-o)>=0.75*mu else 0); D.append(d)
def fit(idx,cols):
    w=[0.0]*len(cols)
    for _ in range(4000):
        gr=[0.0]*len(cols)
        for i in idx:
            z=sum(w[k]*X[i][c] for k,c in enumerate(cols)); p=1/(1+math.exp(-z))
            for k,c in enumerate(cols): gr[k]+=(Y[i]-p)*X[i][c]
        w=[w[k]+0.5*gr[k]/len(idx) for k in range(len(cols))]
    return w
def auc(idx,cols,w):
    sc=[(sum(w[k]*X[i][c] for k,c in enumerate(cols)),Y[i]) for i in idx]
    pos=[s for s,y in sc if y]; neg=[s for s,y in sc if not y]
    return sum((a>b)+0.5*(a==b) for a in pos for b in neg)/(len(pos)*len(neg))
tr=[i for i,d in enumerate(D) if d<'2026']; te=[i for i,d in enumerate(D) if d>='2026']
print('train',len(tr),D[tr[0]],'test',len(te),'base rate test',sum(Y[i] for i in te)/len(te))
for name,cols in (('GEX',[0,1,2]),('GEX+VIX1D/VIX',[0,1,2,3]),('GEX+jobs',[0,1,2,4]),('GEX+gap',[0,1,2,5]),('all',[0,1,2,3,4,5])):
    w=fit(tr,cols); print(f'{name:15s} train AUC {auc(tr,cols,w):.3f}  test AUC {auc(te,cols,w):.3f}  w={[round(x,2) for x in w]}')
for name,cols in (('GEX',[0,1,2]),('all',[0,1,2,3,4,5])):
    w=fit(tr,cols); sc=sorted(((sum(w[k]*X[i][c] for k,c in enumerate(cols)),Y[i]) for i in te),reverse=True)
    n=len(sc)//5; top=sc[:n]; bot=sc[-n:]
    print(f'{name}: test top 20% days explode {100*sum(y for s,y in top)/n:.0f}% (n={n}), bottom 20% {100*sum(y for s,y in bot)/n:.0f}%')
