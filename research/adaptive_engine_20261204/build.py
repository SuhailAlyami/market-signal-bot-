"""Condition table: one row per (session, decision time). Features use only data known at the decision time.
Outcomes: buy ATM 0DTE call / put / straddle, exit at the close (intrinsic) or after 60 min (BS), option prices from
s = K*VIX1D/100/0.7979*sqrt(minutes_left/330), K=0.0367 (2 real IBKR quotes), 0.3 pt cost per leg."""
import gzip, csv, glob, os, sys, math, json, pickle
from datetime import datetime, timezone, date
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York'); S=sys.argv[1]; K=0.0367; COST=0.3
N_=lambda x: 0.5*(1+math.erf(x/math.sqrt(2)))
def call(S0,X,s):
    if s<=1e-9: return max(S0-X,0)
    d1=(math.log(S0/X)+s*s/2)/s; return S0*N_(d1)-X*N_(d1-s)
def put(S0,X,s): return call(S0,X,s)-S0+X
def sig(v,mins): return K*v/100/0.7979*math.sqrt(max(mins,0)/330)
r=json.load(open(S+'/data/vix1d_1h.json'))['chart']['result'][0]; v1={}
for t,c in zip(r['timestamp'],r['indicators']['quote'][0]['close']):
    if c: x=datetime.fromtimestamp(t,timezone.utc).astimezone(NY); v1[(x.date().isoformat(),x.hour*60+x.minute+60)]=c  # keyed by bar END
gex={x['date']:float(x['gex']) for x in csv.DictReader(open(S+'/data/DIX.csv'))}; gd=sorted(gex)
vr=json.load(open(S+'/data/long_%5EVIX.json'))['chart']['result'][0]
vix={datetime.fromtimestamp(t,timezone.utc).astimezone(NY).date().isoformat():c for t,c in zip(vr['timestamp'],vr['indicators']['quote'][0]['close']) if c}
FOMC={'2025-01-29','2025-03-19','2025-05-07','2025-06-18','2025-07-30','2025-09-17','2025-10-29','2025-12-10','2026-01-28','2026-03-18','2026-04-29','2026-06-17','2026-07-29','2026-09-16','2026-10-28'}
days={}
for f in sorted(glob.glob(S+'/duka/data/archive/dukascopy/spx_history/GSPC/*.csv.gz')):
    m={}
    for x in csv.DictReader(gzip.open(f,'rt')):
        t=datetime.fromisoformat(x['timestamp']).astimezone(NY); k=t.hour*60+t.minute
        if 570<=k<960: m[k]=(float(x['Open']),float(x['High']),float(x['Low']),float(x['Close']))
    if len(m)>=370 and 570 in m and 959 in m: days[os.path.basename(f)[:10]]=m
ds=sorted(days); rows=[]
for p,d in zip(ds,ds[1:]):
    m=days[d]; pm=days[p]; pv=[x for x in vix if x<d]; pg=[x for x in gd if x<d]
    if not pv or not pg: continue
    pc=pm[959][3]; mu=pc*vix[pv[-1]]/100/math.sqrt(252)
    pdh=max(b[1] for b in pm.values()); pdl=min(b[2] for b in pm.values())
    o=m[570][0]; close=m[959][3]
    orh=max(m[k][1] for k in range(570,600) if k in m); orl=min(m[k][2] for k in range(570,600) if k in m)
    dd=date.fromisoformat(d); g=gex[pg[-1]]
    nxt=ds[ds.index(d)+1] if ds.index(d)+1<len(ds) else None
    for T in (630,690,750,810,870):
        v=v1.get((d,T))
        if not v or T not in m: continue
        s=m[T][3]; ks=[k for k in range(570,T+1) if k in m]
        hi=max(m[k][1] for k in ks); lo=min(m[k][2] for k in ks)
        pr=[m[k][3] for k in ks]; rets=[math.log(b/a) for a,b in zip(pr,pr[1:])]
        rv=math.sqrt(sum(x*x for x in rets)/len(rets)*390*252)*100
        last30=(s-m[T-30][3])/mu if T-30 in m else 0
        f=dict(
          gex='neg/low' if g<1.56e9 else 'mid' if g<2.71e9 else 'high',
          v1d=v, news='jobs' if dd.weekday()==4 and dd.day<=7 else 'fomc' if d in FOMC else 'none',
          gap=(o-pc)/mu, mv=(s-o)/mu, last30=last30, rvq=rv/v,
          pdl='above_pdh' if s>pdh else 'below_pdl' if s<pdl else 'inside',
          orng='above_or' if s>orh else 'below_or' if s<orl else 'inside',
          rng=(hi-lo)/mu, posr=(s-lo)/(hi-lo) if hi>lo else 0.5,
          dow=dd.weekday(), mon='first' if p[:7]!=d[:7] else 'last' if nxt and nxt[:7]!=d[:7] else 'mid')
        X=round(s/5)*5; s0=sig(v,960-T); c0,p0=call(s,X,s0),put(s,X,s0)
        out={}
        out['call_close']=max(close-X,0)-c0-2*COST; out['put_close']=max(X-close,0)-p0-2*COST
        out['strad_close']=out['call_close']+out['put_close']
        e=T+60; 
        if e<960 and e in m:
            s1=sig(v,960-e); se=m[e][3]
            out['call_60']=call(se,X,s1)-c0-2*COST; out['put_60']=put(se,X,s1)-p0-2*COST; out['strad_60']=out['call_60']+out['put_60']
        out['long_close']=close-s-0.5; out['short_close']=s-close-0.5
        if e<960 and e in m: out['long_60']=m[e][3]-s-0.5; out['short_60']=s-m[e][3]-0.5
        out['prem']=c0
        rows.append(dict(d=d,T=T,f=f,o=out))
pickle.dump(rows,open(S+'/engine/rows.pkl','wb')); print(len(rows),'rows',len({r["d"] for r in rows}),'days')
