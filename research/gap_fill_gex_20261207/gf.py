"""Opening-gap fill on high-GEX days (backlog item, 2026-12-07). High dealer gamma damps moves, so overnight gaps
might fill. Gap = 09:35 close (tradeable, after the first 5 minutes) vs the prior 15:59 close, |gap| >= 0.1%.
Fade it at the 09:35 close: target = prior close (fill), stop = the same distance on the other side (1R = gap left),
exit at 12:00 (NOON) or 15:55 (EOD). Filter on the prior-day GEX rank in its trailing 252 days: ALL / HIGH (> 2/3) /
LOW (< 1/3, control). 0.5 pt cost, 1m exits. Dukascopy US500 1m 2025 / 2026 + Yahoo Nov-Dec. 6 variants."""
import sys,os,csv,bisect,statistics as st,math
S=sys.argv[1]; sys.argv=['x',S]
R0=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(R0,'liquidity_run_20261205','lrun.py')).read().split('days=load()')[0])
G=sorted((r['date'],float(r['gex'])) for r in csv.DictReader(open(os.path.join(S,'DIX.csv')))); GD=[g[0] for g in G]
def grank(d):
    i=bisect.bisect_left(GD,d)-1
    if i<251: return None
    w=[g for _,g in G[i-251:i+1]]; return sum(x<w[-1] for x in w)/len(w)
days=load(); ds=sorted(days); res={}
for p,d in zip(ds,ds[1:]):
    pm=days[p]; m=days[d]; pc=pm[max(pm)][3]; rk=grank(d)
    if rk is None or 574 not in m: continue
    e=m[574][3]; gap=e-pc
    if abs(gap)<0.001*pc: continue
    sd=-1 if gap>0 else 1; r=abs(gap); stop=e-sd*r
    for ex,end in (('NOON',720),('EOD',955)):
        px=None; last=e
        for q in range(575,end):
            z=m.get(q)
            if not z: continue
            if (z[2]<=stop) if sd>0 else (z[1]>=stop): px=stop; break
            if (z[1]>=pc) if sd>0 else (z[2]<=pc): px=pc; break
            last=z[3]
        px=last if px is None else px; R=(sd*(px-e)-0.5)/r
        for fl,ok in (('ALL',True),('HIGH',rk>2/3),('LOW',rk<1/3)):
            if ok: res.setdefault((fl,ex),[]).append((d,R,sd*(px-e)-0.5))
def stat(x):
    if len(x)<5: return f"n={len(x)}"
    R=[a for a,_ in x]; P=[b for _,b in x]; mu=st.mean(R); se=st.stdev(R)/math.sqrt(len(R))
    return f"n={len(x):3d} R={mu:+.3f} t={mu/se:+.1f} pts={st.mean(P):+.2f} fill={100*sum(a>0 for a in R)/len(R):.0f}%"
for k,v in sorted(res.items()):
    a=[(r,q) for d,r,q in v if d<'2026']; b=[(r,q) for d,r,q in v if '2026'<=d<'2026-11-11']; c=[(r,q) for d,r,q in v if d>='2026-11-11']
    print(f"{k[0]:4s} {k[1]:4s} | 2025 {stat(a):46s} | 2026 {stat(b):46s} | Nov-Dec {stat(c)}")
