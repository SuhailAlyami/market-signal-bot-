"""Opening-range breakout on low-GEX days (research backlog item, 2026-12-06). OR = 09:30-10:00 high/low.
Entry: first 5m close beyond the OR between 10:00 and 12:00 NY, in the break direction, at that close.
Stop = OR midpoint. Target 2R or hold to 15:55 (EOD). Filter on the previous day's GEX rank in its trailing 252 days
(causal): ALL / LOW (< 1/3) / BELOWMED (< 1/2). 0.5 pt cost, exits on 1m bars. Pre-registered: 6 variants,
choice on 2025, judged on 2026 (+ Yahoo Nov-Dec). Dukascopy US500 1m."""
import sys,os,csv,bisect,statistics as st,math
S=sys.argv[1]; sys.argv=['x',S]
R0=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(R0,'liquidity_run_20261205','lrun.py')).read().split('days=load()')[0])
G=sorted((r['date'],float(r['gex'])) for r in csv.DictReader(open(os.path.join(S,'DIX.csv')))); GD=[g[0] for g in G]
def rank(d):
    i=bisect.bisect_left(GD,d)-1
    if i<251: return None
    w=[g for _,g in G[i-251:i+1]]; return sum(x<w[-1] for x in w)/len(w)
F={'ALL':lambda r:True,'LOW':lambda r:r<1/3,'BELOWMED':lambda r:r<0.5}
days=load(); res={}
for d,m in days.items():
    rk=rank(d)
    if rk is None: continue
    orb=[m[q] for q in range(570,600) if q in m]
    if len(orb)<20: continue
    H=max(z[1] for z in orb); L=min(z[2] for z in orb); mid=(H+L)/2
    B=agg(m,5); tr=None
    for b in B:
        if not 600<=b[0]<720: continue
        if b[4]>H: tr=(1,b[4],b[0]+5); break
        if b[4]<L: tr=(-1,b[4],b[0]+5); break
    if not tr: continue
    sd,e,t0=tr; r=abs(e-mid)
    if r<0.5: continue
    for tg in ('2R','EOD'):
        tgt=e+sd*2*r if tg=='2R' else None; px=None; last=e
        for q in range(t0,956):
            z=m.get(q)
            if not z: continue
            if (z[2]<=mid) if sd>0 else (z[1]>=mid): px=mid; break
            if tgt is not None and ((z[1]>=tgt) if sd>0 else (z[2]<=tgt)): px=tgt; break
            last=z[3]
        px=last if px is None else px
        for fn,f in F.items():
            if f(rk): res.setdefault((fn,tg),[]).append((d,(sd*(px-e)-0.5)/r,sd*(px-e)-0.5))
def stat(x):
    if len(x)<5: return (len(x),None,None,f"n={len(x):3d}")
    mu=st.mean(x); se=st.stdev(x)/math.sqrt(len(x)); return (len(x),mu,mu/se,f"n={len(x):3d} R={mu:+.3f} t={mu/se:+.1f}")
rows=[]
for k,v in sorted(res.items()):
    a=[r for d,r,_ in v if d<'2026']; b=[r for d,r,_ in v if '2026'<=d<'2026-11-11']; c=[r for d,r,_ in v if d>='2026-11-11']
    pa=st.mean([p for d,_,p in v if d<'2026']); pb=st.mean([p for d,_,p in v if '2026'<=d<'2026-11-11'])
    sa,sb,sc=stat(a),stat(b),stat(c); rows.append((k,sa,sb))
    print(f"{k[0]:8s} {k[1]:3s} | 2025 {sa[3]:24s} pts={pa:+.2f} | 2026 {sb[3]:24s} pts={pb:+.2f} | Nov-Dec {sc[3]}")
best=max((r for r in rows if r[1][2] is not None),key=lambda r:r[1][2])
print('\nchosen on 2025:',best[0],best[1][3],'-> 2026',best[2][3])
