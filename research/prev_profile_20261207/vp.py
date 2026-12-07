"""Previous-day volume profile levels (owner video 2026-12-07, qima_app17): POC, value-area high/low (70%) of the prior
RTH session; when price comes back to a level today, a clean rejection gives a move the other way, in the direction
of the higher timeframe. SPX proxy: Dukascopy US500 1m RTH with CFD volume (not exchange volume), 2025 / 2026.
Signal: bar (5m or 30m) closing 10:00-15:00 NY whose low touched a level from above and closed back above it (long),
or whose high touched from below and closed back below (short); enter at the close, stop beyond the bar's extreme,
target 2R, exit by 15:55; 0.5 pt cost; 1m exits; earliest trade per day per variant.
Levels: POC / VA (VAH or VAL) / ANY. HTF filter: TREND = trade only in the direction of the prior day (close vs open);
NONE = both. 12 variants; choose on 2025, judge on 2026."""
import sys,os,gzip,csv,glob,statistics as st,math
from datetime import datetime
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York'); S=sys.argv[1]
days={}
for f in sorted(glob.glob(S+'/duka/data/archive/dukascopy/spx_history/GSPC/*.csv.gz')):
    m={}
    for x in csv.DictReader(gzip.open(f,'rt')):
        t=datetime.fromisoformat(x['timestamp']).astimezone(NY); k=t.hour*60+t.minute
        if 570<=k<960: m[k]=(float(x['Open']),float(x['High']),float(x['Low']),float(x['Close']),float(x['Volume'] or 0))
    if len(m)>=370: days[os.path.basename(f)[:10]]=m
def agg(m,tf):
    B=[]
    for s in range(570,960,tf):
        g=[m[q] for q in range(s,s+tf) if q in m]
        if g: B.append((s,g[0][0],max(y[1] for y in g),min(y[2] for y in g),g[-1][3]))
    return B
def profile(m):
    H={}
    for z in m.values():
        lo,hi=int(z[2]*2),int(z[1]*2); w=z[4]/(hi-lo+1)
        for b in range(lo,hi+1): H[b]=H.get(b,0)+w
    ks=sorted(H); tot=sum(H.values()); p=max(H,key=H.get); i=j=ks.index(p); acc=H[p]
    while acc<0.7*tot and (i>0 or j<len(ks)-1):
        up=H[ks[j+1]] if j<len(ks)-1 else -1; dn=H[ks[i-1]] if i>0 else -1
        if up>=dn: j+=1; acc+=up
        else: i-=1; acc+=dn
    return (p+0.5)/2,(ks[j]+0.5)/2,(ks[i]+0.5)/2
def ex(m,sd,e,stop,tgt,t0):
    last=e
    for q in range(t0,956):
        z=m.get(q)
        if not z: continue
        if (z[2]<=stop) if sd>0 else (z[1]>=stop): return stop
        if (z[1]>=tgt) if sd>0 else (z[2]<=tgt): return tgt
        last=z[3]
    return last
ds=sorted(days); res={}
for p,d in zip(ds,ds[1:]):
    pm=days[p]; ks=sorted(pm); trend=1 if pm[ks[-1]][3]>pm[ks[0]][0] else -1
    POC,VAH,VAL=profile(pm); m=days[d]
    for tf in (5,30):
        B=agg(m,tf); seen=set()
        for t,o,h,l,c in B:
            if not 600<=t+tf<=900: continue
            for lv,L in (('POC',POC),('VA',VAH),('VA',VAL)):
                for sd in (1,-1):
                    hit=(l<=L<c and o>L) if sd>0 else (h>=L>c and o<L)
                    if not hit: continue
                    stop=l if sd>0 else h; r=abs(c-stop)
                    if r<0.5: continue
                    px=ex(m,sd,c,stop,c+sd*2*r,t+tf); R=(sd*(px-c)-0.5)/r
                    for lvn in (lv,'ANY'):
                        for fl in ('NONE','TREND'):
                            if fl=='TREND' and sd!=trend: continue
                            key=(tf,lvn,fl)
                            if key in seen: continue
                            seen.add(key); res.setdefault(key,[]).append((d,R))
def stat(x):
    if len(x)<5: return (len(x),None,None,f"n={len(x):3d}")
    mu=st.mean(x); se=st.stdev(x)/math.sqrt(len(x)); return (len(x),mu,mu/se,f"n={len(x):3d} R={mu:+.3f} t={mu/se:+.1f}")
rows=[]
for k,v in sorted(res.items()):
    a=[r for d,r in v if d<'2026']; b=[r for d,r in v if d>='2026']
    sa,sb=stat(a),stat(b); rows.append((k,sa,sb))
    print(f"{k[0]:2d}m {k[1]:3s} {k[2]:5s} | 2025 {sa[3]:24s} | 2026 {sb[3]}")
best=max((r for r in rows if r[1][2] is not None and r[1][0]>=30),key=lambda r:r[1][2])
print('\nchosen on 2025:',best[0],best[1][3],'-> 2026',best[2][3])
print('positive both years:',sum(1 for r in rows if r[1][1] and r[2][1] and r[1][1]>0 and r[2][1]>0),'of',len(rows))
