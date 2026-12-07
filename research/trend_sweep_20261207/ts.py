"""Trend + rejected sweep (owner video 2026-12-07, zeinzakitrading): in an up-trend the price refuses to continue
below swing lows (sweep then rejection -> continuation up); in a down-trend it refuses to continue above highs.
Long: bar low < lowest low of the previous 10 bars and the bar closes back above it, while the trend is up; enter at
the close, stop at the sweep low, target 2R, exit by 15:55; short mirrored. Bars 10:00-15:00 NY, 5m / 15m.
Trend definitions (pre-registered): NONE (baseline, both sides) / OPEN (close vs 09:30 open) / PDC (vs prior-day
close) / H1 (close vs the close 60 min earlier). 0.5 pt cost, 1m exits, earliest trade per day per variant.
SPX Dukascopy 2025 / 2026 + Yahoo Nov-Dec. Choose on 2025, judge on 2026."""
import sys,os,statistics as st,math
S=sys.argv[1]; sys.argv=['x',S]
R0=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(R0,'liquidity_run_20261205','lrun.py')).read().split('days=load()')[0])
def ex(m,sd,e,stop,tgt,t0):
    last=e
    for q in range(t0,956):
        z=m.get(q)
        if not z: continue
        if (z[2]<=stop) if sd>0 else (z[1]>=stop): return stop
        if (z[1]>=tgt) if sd>0 else (z[2]<=tgt): return tgt
        last=z[3]
    return last
days=load(); ds=sorted(days); res={}
for p,d in zip(ds,ds[1:]):
    m=days[d]; pc=days[p][max(days[p])][3]; op=m.get(570,(None,))[0]
    if op is None: continue
    for tf in (5,15):
        B=agg(m,tf); n1=60//tf; seen=set()
        for i in range(10,len(B)):
            t,o,h,l,c=B[i]
            if not 600<=t<=900: continue
            for sd in (1,-1):
                lo=min(b[3] for b in B[i-10:i]); hi=max(b[2] for b in B[i-10:i])
                if not ((l<lo<c) if sd>0 else (h>hi>c)): continue
                stop=l if sd>0 else h; r=abs(c-stop)
                if r<0.5: continue
                tr={'NONE':True,'OPEN':sd*(c-op)>0,'PDC':sd*(c-pc)>0,'H1':i>=n1 and sd*(c-B[i-n1][4])>0}
                px=None
                for k,ok in tr.items():
                    if not ok or (tf,k) in seen: continue
                    if px is None: px=ex(m,sd,c,stop,c+sd*2*r,t+tf)
                    seen.add((tf,k)); res.setdefault((tf,k),[]).append((d,(sd*(px-c)-0.5)/r))
def stat(x):
    if len(x)<5: return (len(x),None,None,f"n={len(x):3d}")
    mu=st.mean(x); se=st.stdev(x)/math.sqrt(len(x)); return (len(x),mu,mu/se,f"n={len(x):3d} R={mu:+.3f} t={mu/se:+.1f}")
rows=[]
for k,v in sorted(res.items()):
    a=[r for d,r in v if d<'2026']; b=[r for d,r in v if '2026'<=d<'2026-11-11']; c=[r for d,r in v if d>='2026-11-11']
    sa,sb=stat(a),stat(b); rows.append((k,sa,sb))
    print(f"{k[0]:2d}m {k[1]:4s} | 2025 {sa[3]:24s} | 2026 {sb[3]:24s} | Nov-Dec {stat(c)[3]}")
best=max((r for r in rows if r[1][2] is not None and r[0][1]!='NONE'),key=lambda r:r[1][2])
print('\nchosen on 2025:',best[0],best[1][3],'-> 2026',best[2][3])
