"""Liquidity RUN (continuation after a level break), owner video 2026-12-05 (qimatrade).
Level = prior-day high/low (PDHL), 09:30-10:00 range (OR30), or 10-bar extreme (N10). Break bar j: first close beyond
the level (previous close not beyond), bar start 10:00-14:30 and bar index >= 10 (so from 10:20 on 5m). Entries (each a separate variant):
  BASE  close of break bar, stop = break bar's other extreme          (no-filter baseline)
  C50   bar j+1 holds above 50% of bar j and closes in direction -> enter at its close, stop = 50% of bar j... stop=low j
  FVGL  FVG (bars a,b,c with b in {j,j+1}) whose gap contains the level -> limit at gap 50%, stop = low of bar a
  INT   FVG formed inside the leg before the break, below the level (internal liquidity) -> after the break limit at
        gap top, stop = gap bottom - 0.25*gap... stop = low of the FVG's first bar
5m/15m, target 1R/2R, exit after 60 min, 0.5 pt cost, limit must fill within 6 bars; fills/exits on 1m bars,
stop in the fill minute = loss. First trade per day per variant. Train 2025, test 2026 (+ Yahoo Nov-Dec)."""
import gzip,csv,glob,os,sys,json,statistics as st,math
from datetime import datetime
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York'); S=sys.argv[1]
def load():
    out={}
    for f in sorted(glob.glob(S+'/duka/data/archive/dukascopy/spx_history/GSPC/*.csv.gz')):
        m={}
        for x in csv.DictReader(gzip.open(f,'rt')):
            t=datetime.fromisoformat(x['timestamp']).astimezone(NY); k=t.hour*60+t.minute
            if 570<=k<960: m[k]=(float(x['Open']),float(x['High']),float(x['Low']),float(x['Close']))
        if len(m)>=370: out[os.path.basename(f)[:10]]=m
    SS=json.load(open(S+'/sessions.json'))
    for d in sorted(k for k in SS if k>'2026-11-10'):
        m={}
        for x in csv.DictReader(SS[d]['csv'].splitlines()):
            h,mm=x['time'].split(':'); m[int(h)*60+int(mm)]=(float(x['open']),float(x['high']),float(x['low']),float(x['close']))
        if len(m)>=200: out[d]=m
    return out
def agg(m,tf):
    B=[]
    for s in range(570,960,tf):
        g=[m[q] for q in range(s,s+tf) if q in m]
        if g: B.append((s,g[0][0],max(y[1] for y in g),min(y[2] for y in g),g[-1][3]))
    return B
def run1m(m,side,e,stop,tgt,t0,limit):
    """t0 = first minute the order is live. returns pts or None (no fill)."""
    fm=t0
    if limit:
        fm=None
        for q in range(t0,min(t0+limit,960)):
            z=m.get(q)
            if z and ((z[2]<=e) if side>0 else (z[1]>=e)): fm=q; break
        if fm is None: return None
    last=e
    for q in range(fm,min(fm+60,960)):
        z=m.get(q)
        if not z: continue
        if (z[2]<=stop) if side>0 else (z[1]>=stop): return side*(stop-e)
        if not(limit and q==fm) and ((z[1]>=tgt) if side>0 else (z[2]<=tgt)): return side*(tgt-e)
        last=z[3]
    return side*(last-e)
days=load(); ds=sorted(days); res={}
for p,d in zip(ds,ds[1:]):
    m=days[d]; pm=days[p]; PH=max(b[1] for b in pm.values()); PL=min(b[2] for b in pm.values())
    for tf in (5,15):
        B=agg(m,tf); ORH=max(b[2] for b in B if b[0]<600); ORL=min(b[3] for b in B if b[0]<600)
        for ctx in ('PDHL','OR30','N10'):
            done=set()
            for j in range(10,len(B)-3):
                if not 600<=B[j][0]<=870: continue
                for side in (1,-1):
                    if ctx=='PDHL': L=PH if side>0 else PL
                    elif ctx=='OR30': L=ORH if side>0 else ORL
                    else: L=max(b[2] for b in B[j-10:j]) if side>0 else min(b[3] for b in B[j-10:j])
                    c=B[j][4]; pc=B[j-1][4]
                    if not ((c>L and pc<=L) if side>0 else (c<L and pc>=L)): continue
                    t,o,h,l,_=B[j]; mid=(h+l)/2
                    cand={}
                    cand['BASE']=(c, l if side>0 else h, t+tf, 0)
                    n=B[j+1]
                    if ((n[3]>mid and n[4]>n[1]) if side>0 else (n[2]<mid and n[4]<n[1])):
                        cand['C50']=(n[4], l if side>0 else h, n[0]+tf, 0)
                    for b in (j,j+1):
                        a,cc=B[b-1],B[b+1]
                        if side>0 and cc[3]>a[2] and a[2]<=L<=cc[3]: cand['FVGL']=((a[2]+cc[3])/2,a[3],cc[0]+tf,6*tf); break
                        if side<0 and cc[2]<a[3] and cc[2]<=L<=a[3]: cand['FVGL']=((a[3]+cc[2])/2,a[2],cc[0]+tf,6*tf); break
                    for b in range(j-1,max(j-8,1),-1):     # most recent FVG inside the leg, fully on the near side of the level
                        a,cc=B[b-1],B[b+1]
                        if side>0 and cc[3]>a[2] and cc[3]<L: cand['INT']=(cc[3],a[3],t+tf,6*tf); break
                        if side<0 and cc[2]<a[3] and a[3]>L: cand['INT']=(cc[2],a[2],t+tf,6*tf); break
                    for ent,(e,stop,t0,lim) in cand.items():
                        if (e-stop)*side<0.5: continue
                        for rt in (1,2):
                            key=(ctx,ent,tf,rt)
                            if (key) in done: continue
                            risk=abs(e-stop); pts=run1m(m,side,e,stop,e+side*rt*risk,t0,lim)
                            if pts is None: continue
                            done.add(key); res.setdefault(key,[]).append((d,(pts-0.5)/risk,pts-0.5))
def stat(x):
    if len(x)<5: return f"n={len(x):3d}"
    mu=st.mean(x); se=st.stdev(x)/math.sqrt(len(x)); return f"n={len(x):3d} R={mu:+.3f} t={mu/se:+.1f}"
rows=[]
for k,v in sorted(res.items()):
    a=[r for d,r,_ in v if d<'2026']; b=[r for d,r,_ in v if '2026'<=d<'2026-11-11']; c=[r for d,r,_ in v if d>='2026-11-11']
    pts=[q for d,_,q in v if d>='2026']
    print(f"{k[0]:5s} {k[1]:5s} {k[2]:2d}m {k[3]}R | 2025 {stat(a):24s} | 2026 {stat(b):24s} | Nov-Dec {stat(c):12s} | pts26 {st.mean(pts) if pts else 0:+.2f}")
