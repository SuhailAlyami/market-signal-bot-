"""Sweep -> MSS -> FVG, entry at the FVG midpoint (CE), stop under the sweep low, target the prior-day high (owner video
2026-12-07, structure-art; same model as research/sweep_mss_fvg_20261206 but with a CE limit entry and PDH target).
Long (short mirrored on negated prices): sweep = bar low below the lowest low of the previous N bars (N = 10 / 20)
and a close back above it; MSS = within 8 bars a close above the highest high of the 5 bars before the sweep, with a
bullish FVG inside that move (last one); entry = limit at the gap midpoint within 12 bars after the MSS (fill first;
stop in the fill minute = loss); stop = sweep low; targets: PDH (prior-day high, needs >= 1R) / 2R / 3R.
5m / 15m, sweep 10:00-14:30 NY, exit by 15:55, 0.5 pt cost, 1m exits, earliest trade per day per variant.
Dukascopy US500 1m 2025 / 2026 + Yahoo Nov-Dec. Choose on 2025, judge on 2026."""
import sys,os,statistics as st,math
S=sys.argv[1]; sys.argv=['x',S]
R0=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(R0,'liquidity_run_20261205','lrun.py')).read().split('days=load()')[0])
def ex(m,e,stop,tgt,t0,fmin):
    last=e
    for q in range(t0,956):
        z=m.get(q)
        if not z: continue
        if z[2]<=stop: return stop
        if q!=fmin and z[1]>=tgt: return tgt
        last=z[3]
    return last
def setups(B,m,N,tf):
    out=[]
    for j in range(N,len(B)-3):
        if not 600<=B[j][0]<=870: continue
        lo=min(b[3] for b in B[j-N:j])
        if not (B[j][3]<lo<B[j][4]): continue
        sh=max(b[2] for b in B[max(0,j-5):j]); sl=B[j][3]; mss=None
        for k in range(j+1,min(j+9,len(B))):
            if B[k][3]<sl: break
            if B[k][4]>sh: mss=k; break
        if mss is None: continue
        gap=None
        for c in range(j+2,mss+1):
            if B[c][3]>B[c-2][2]: gap=(B[c-2][2],B[c][3])
        if gap is None: continue
        e=(gap[0]+gap[1])/2; t0=B[mss][0]+tf
        fm=next((q for q in range(t0,min(t0+12*tf,956)) if q in m and m[q][2]<=e),None)
        if fm is None or (m[fm][2]<=sl): 
            if fm is not None: out.append((e,sl,fm))
            continue
        out.append((e,sl,fm))
    return out
days=load(); ds=sorted(days); res={}
for p,d in zip(ds,ds[1:]):
    pm=days[p]; PH=max(z[1] for z in pm.values()); PL=min(z[2] for z in pm.values()); best={}
    for sd in (1,-1):
        m={k:((v[0],v[1],v[2],v[3]) if sd>0 else (-v[0],-v[2],-v[1],-v[3])) for k,v in days[d].items()}
        T=PH if sd>0 else -PL
        for tf in (5,15):
            for N in (10,20):
                for e,stop,fm in setups(agg(m,tf),m,N,tf):
                    r=e-stop
                    if r<0.5: continue
                    for tg in ('PDH','2R','3R'):
                        tgt=T if tg=='PDH' else e+(2 if tg=='2R' else 3)*r
                        if tg=='PDH' and T-e<r: continue
                        key=(tf,N,tg)
                        if key in best and best[key][0]<=fm: continue
                        px=ex(m,e,stop,tgt,fm,fm); best[key]=(fm,(px-e-0.5)/r)
    for k,(t,R) in best.items(): res.setdefault(k,[]).append((d,R))
def stat(x):
    if len(x)<5: return (len(x),None,None,f"n={len(x):3d}")
    mu=st.mean(x); se=st.stdev(x)/math.sqrt(len(x)); return (len(x),mu,mu/se,f"n={len(x):3d} R={mu:+.3f} t={mu/se:+.1f}")
rows=[]
for k,v in sorted(res.items()):
    a=[r for d,r in v if d<'2026']; b=[r for d,r in v if '2026'<=d<'2026-11-11']; c=[r for d,r in v if d>='2026-11-11']
    sa,sb,sc=stat(a),stat(b),stat(c); rows.append((k,sa,sb))
    print(f"{k[0]:2d}m N{k[1]} {k[2]:3s} | 2025 {sa[3]:24s} | 2026 {sb[3]:24s} | Nov-Dec {sc[3]}")
best=max((r for r in rows if r[1][2] is not None and r[1][0]>=30),key=lambda r:r[1][2])
print('\nchosen on 2025:',best[0],best[1][3],'-> 2026',best[2][3])
print('positive both years:',sum(1 for r in rows if r[1][1] and r[2][1] and r[1][1]>0 and r[2][1]>0),'of',len(rows))
