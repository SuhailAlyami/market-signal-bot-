"""Asia / London range sweep at the New York open (the popular ICT version), owner request 2026-12-05.
Levels (from Dukascopy US500 CFD 15m bid, 24h, research/data_us500_24h): ASIA = high/low of 20:00-00:00 NY (evening
before), LON = high/low of 02:00-05:00 NY. Trades on the same instrument's 1m RTH bars (Dukascopy US500, 2025-01..
2026-11-10), 5m signal bars, sweep bar start 09:30-11:25 NY.
  sweep long : bar low < range low and close > range low   (short mirror on the range high)
  UNTAKEN    : only if the level was not traded through between 05:00 and 09:30 (from the 15m bars)
  entry SWC  : close of the sweep bar;  ENG: first close beyond the previous bar's high/low within 6 bars (no new extreme)
  stop = sweep extreme; target 1R / 2R; exit after 60 min; 0.5 pt cost; exits on 1m bars. First trade per day.
  BREAK baseline (continuation): first 5m close beyond the level -> follow it, stop = the break bar's other extreme.
Pre-registered selection: best t on 2025, judged once on 2026."""
import gzip,csv,glob,os,sys,statistics as st,math
from datetime import datetime,timezone,timedelta,date
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York'); S=sys.argv[1]; REPO=sys.argv[2]
R1={}
for f in sorted(glob.glob(S+'/duka/data/archive/dukascopy/spx_history/GSPC/*.csv.gz')):
    m={}
    for x in csv.DictReader(gzip.open(f,'rt')):
        t=datetime.fromisoformat(x['timestamp']).astimezone(NY); k=t.hour*60+t.minute
        if 570<=k<960: m[k]=(float(x['Open']),float(x['High']),float(x['Low']),float(x['Close']))
    if len(m)>=370: R1[os.path.basename(f)[:10]]=m
B15=[]
for x in csv.DictReader(gzip.open(REPO+'/research/data_us500_24h/us500_m15_bid.csv.gz','rt')):
    o,h,l,c=(float(x[k]) for k in ('open','high','low','close'))
    if o==h==l==c: continue
    B15.append((datetime.fromtimestamp(int(x['timestamp'])/1000,timezone.utc).astimezone(NY),o,h,l,c))
import bisect; TS=[b[0] for b in B15]
def rng(t0,t1):
    g=B15[bisect.bisect_left(TS,t0):bisect.bisect_left(TS,t1)]
    return (max(b[2] for b in g),min(b[3] for b in g)) if len(g)>=6 else None
def agg(m,tf=5):
    B=[]
    for s in range(570,960,tf):
        g=[m[q] for q in range(s,s+tf) if q in m]
        if g: B.append((s,g[0][0],max(y[1] for y in g),min(y[2] for y in g),g[-1][3]))
    return B
def exit1m(m,side,e,stop,tgt,t0):
    last=e
    for q in range(t0,min(t0+60,960)):
        z=m.get(q)
        if not z: continue
        if (z[2]<=stop) if side>0 else (z[1]>=stop): return stop
        if (z[1]>=tgt) if side>0 else (z[2]<=tgt): return tgt
        last=z[3]
    return last
res={}
for d,m in R1.items():
    D=date.fromisoformat(d); day0=datetime(D.year,D.month,D.day,tzinfo=NY)
    A=rng((day0-timedelta(days=1)).replace(hour=20), day0)       # Monday: Sunday 20:00-00:00
    Lr=rng(day0.replace(hour=2),day0.replace(hour=5)); pre=rng(day0.replace(hour=5),day0.replace(hour=9,minute=30))
    if not A or not Lr or not pre: continue
    B=agg(m)
    for lv,(H,L) in (('ASIA',A),('LON',Lr),('BOTH',(None,None))):
        for unt in ('ALL','UNTAKEN'):
            if lv=='BOTH': cands=[(A[0],-1),(A[1],1),(Lr[0],-1),(Lr[1],1)]
            else: cands=[(H,-1),(L,1)]
            if unt=='UNTAKEN': cands=[(x,s) for x,s in cands if (pre[1]>x if s>0 else pre[0]<x)]
            done=set()
            for j in range(1,len(B)):
                t,o,h,l,c=B[j]
                if t>685: break
                for x,side in cands:
                    sw=(l<x<c) if side>0 else (h>x>c)
                    br=((c>x>=B[j-1][4]) if side<0 else (c<x<=B[j-1][4]))   # break beyond -> continuation side = -side
                    trades=[]
                    if sw:
                        ext=l if side>0 else h
                        trades.append(('SWC',side,c,ext,t+5))
                        for k in range(j+1,min(j+7,len(B))):
                            q=B[k]
                            if (q[3]<ext) if side>0 else (q[2]>ext): break
                            if (q[4]>B[k-1][2]) if side>0 else (q[4]<B[k-1][3]):
                                trades.append(('ENG',side,q[4],ext,q[0]+5)); break
                    if br:
                        trades.append(('BREAK',-side,c,(l if side<0 else h),t+5))
                    for ent,sd,e,stop,t0 in trades:
                        if (e-stop)*sd<0.5: continue
                        for rt in (1,2):
                            key=(lv,unt,ent,rt)
                            if key in done: continue
                            done.add(key); px=exit1m(m,sd,e,stop,e+sd*rt*abs(e-stop),t0)
                            res.setdefault(key,[]).append((d,(sd*(px-e)-0.5)/abs(e-stop),sd*(px-e)-0.5))
def stat(x):
    if len(x)<5: return (len(x),None,None,f"n={len(x):3d}")
    mu=st.mean(x); se=st.stdev(x)/math.sqrt(len(x)); return (len(x),mu,mu/se,f"n={len(x):3d} R={mu:+.3f} t={mu/se:+.1f} pts={0:+.1f}")
rows=[]
for k,v in sorted(res.items()):
    a=[r for d,r,_ in v if d<'2026']; b=[r for d,r,_ in v if d>='2026']
    pa=st.mean([p for d,_,p in v if d<'2026'] or [0]); pb=st.mean([p for d,_,p in v if d>='2026'] or [0])
    sa,sb=stat(a),stat(b); rows.append((k,sa,sb))
    print(f"{k[0]:4s} {k[1]:7s} {k[2]:5s} {k[3]}R | 2025 {sa[3][:-9]} pts={pa:+.2f} | 2026 {sb[3][:-9]} pts={pb:+.2f}")
best=max((r for r in rows if r[1][2] is not None and r[1][0]>=30),key=lambda r:r[1][2])
print('\nchosen on 2025:',best[0],best[1][3][:-9],'-> 2026',best[2][3][:-9])
print('positive both years:',sum(1 for r in rows if r[1][1] and r[2][1] and r[1][1]>0 and r[2][1]>0),'of',len(rows))
