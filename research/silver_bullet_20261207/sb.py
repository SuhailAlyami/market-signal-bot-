"""ICT Silver Bullet (owner video 2026-12-07, qima_app28): the 09:30-10:00 range holds buy-side / sell-side liquidity;
in the 10:00-11:00 NY window price sweeps one side, then a CHoCH with an FVG; enter in the FVG against the sweep,
stop beyond the sweep, target the opposite liquidity (other side of the range) or 1:3.
Short after a sweep of the range high (long mirrored on negated prices):
  sweep : bar high > range high (bar start 10:00-10:55)
  CHoCH : within 10 bars a close below the lowest low of the 3 bars before the sweep extreme (no new high first)
  FVG   : bearish FVG inside the move from the sweep to the CHoCH bar (last one); entry = limit at its midpoint,
          filled within 10 bars and before 11:30; stop = sweep high (highest high up to the fill)
  target: OPP = range low (needs >= 1R) or 3R; exit at 12:00 NY. 1m and 5m bars, 0.5 pt cost, 1m fills/exits
          (stop in the fill minute = loss), earliest trade per day per variant.
Dukascopy US500 1m 2025 / 2026 + Yahoo Nov-Dec. Choose on 2025, judge on 2026."""
import sys,os,statistics as st,math
S=sys.argv[1]; sys.argv=['x',S]
R0=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(R0,'liquidity_run_20261205','lrun.py')).read().split('days=load()')[0])
def ex(m,e,stop,tgt,t0):
    last=e
    for q in range(t0,720):
        z=m.get(q)
        if not z: continue
        if z[1]>=stop: return stop
        if q!=t0 and z[2]<=tgt: return tgt
        last=z[3]
    return last
def setups(B,m,tf,H):
    for j,b in enumerate(B):
        if not 600<=b[0]<=655 or j<3: continue
        if b[2]<=H: continue
        ext=b[2]; ch=None
        for k in range(j+1,min(j+11,len(B))):
            if B[k][2]>ext: ext=B[k][2]; continue
            ref=min(x[3] for x in B[max(0,j-3):j])
            if B[k][4]<ref: ch=k; break
        if ch is None: return None
        gap=None
        for c in range(j+2,ch+1):
            if B[c][2]<B[c-2][3]: gap=(B[c][2],B[c-2][3])
        if gap is None: return None
        e=(gap[0]+gap[1])/2; t0=B[ch][0]+tf; stop=ext
        for q in range(t0,min(t0+10*tf,690)):
            z=m.get(q)
            if not z: continue
            if z[1]>=e: return (e,max(stop,z[1]) if z[1]>stop else stop,q)
            stop=max(stop,z[1])
        return None
    return None
days=load(); res={}
for d,m0 in days.items():
    best={}
    for sd in (-1,1):
        m={k:((v[0],v[1],v[2],v[3]) if sd<0 else (-v[0],-v[2],-v[1],-v[3])) for k,v in m0.items()}
        orb=[m[q] for q in range(570,600) if q in m]
        if len(orb)<20: continue
        H=max(z[1] for z in orb); L=min(z[2] for z in orb)
        for tf in (1,5):
            s=setups(agg(m,tf),m,tf,H)
            if not s: continue
            e,stop,fm=s; r=stop-e
            if r<0.5: continue
            for tg in ('OPP','3R'):
                tgt=L if tg=='OPP' else e-3*r
                if tg=='OPP' and e-L<r: continue
                key=(tf,tg)
                if key in best and best[key][0]<=fm: continue
                px=ex(m,e,stop,tgt,fm); best[key]=(fm,(e-px-0.5)/r)
    for k,(t,R) in best.items(): res.setdefault(k,[]).append((d,R))
def stat(x):
    if len(x)<5: return (len(x),None,None,f"n={len(x):3d}")
    mu=st.mean(x); se=st.stdev(x)/math.sqrt(len(x)); return (len(x),mu,mu/se,f"n={len(x):3d} R={mu:+.3f} t={mu/se:+.1f}")
for k,v in sorted(res.items()):
    a=[r for d,r in v if d<'2026']; b=[r for d,r in v if '2026'<=d<'2026-11-11']; c=[r for d,r in v if d>='2026-11-11']
    print(f"{k[0]}m {k[1]:3s} | 2025 {stat(a)[3]:24s} | 2026 {stat(b)[3]:24s} | Nov-Dec {stat(c)[3]}")
