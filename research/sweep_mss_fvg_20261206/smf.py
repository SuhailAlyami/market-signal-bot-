"""Sweep -> MSS -> FVG -> engulfing (owner video 2026-12-06, qima). Long (short = same on negated prices):
  1 sweep: a bar's low goes below the lowest low of the previous N bars (N=10 / 20) and the bar closes back above it
  2 MSS: within 8 bars a close above the highest high of the 5 bars before the sweep bar (last structure high),
         and a bullish FVG (a,b,c) formed inside that move (bars from the sweep to the MSS bar)
  3 within 12 bars after MSS the first touch of the FVG (low <= gap top); invalid if a bar closes below the gap bottom
  4 entry: first bullish bar from the touch on (within 6 bars) closing above the previous bar's high (engulfing),
         at its close; stop = gap bottom; target LIQ = highest high of the (up to) 20 bars before the sweep (needs >= 1R) or 2R
5m / 15m, sweep 10:00-14:30 NY, exit by 15:55, 0.5 pt cost, exits on 1m bars. Earliest trade per day per variant.
Dukascopy US500 1m 2025 (train) / 2026 (test) + Yahoo ^GSPC Nov-Dec 2026."""
import sys,os,statistics as st,math
S=sys.argv[1]; sys.argv=['x',S]
R0=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(R0,'liquidity_run_20261205','lrun.py')).read().split('days=load()')[0])
def ex(m,e,stop,tgt,t0):
    last=e
    for q in range(t0,956):
        z=m.get(q)
        if not z: continue
        if z[2]<=stop: return stop
        if z[1]>=tgt: return tgt
        last=z[3]
    return last
def setups(B,N,tf):
    out=[]
    for j in range(N,len(B)-3):
        if not 600<=B[j][0]<=870: continue
        lo=min(b[3] for b in B[j-N:j])
        if not (B[j][3]<lo<B[j][4]): continue
        sh=max(b[2] for b in B[j-5:j]); liq=max(b[2] for b in B[max(0,j-20):j])
        mss=None
        for k in range(j+1,min(j+9,len(B))):
            if B[k][4]>sh: mss=k; break
        if mss is None: continue
        gap=None
        for c in range(j+2,mss+1):
            a,cc=B[c-2],B[c]
            if cc[3]>a[2]: gap=(a[2],cc[3])
        if gap is None: continue
        gb,gt=gap; tch=None
        for k in range(mss+1,min(mss+13,len(B))):
            if B[k][4]<gb: break
            if B[k][3]<=gt: tch=k; break
        if tch is None: continue
        for k in range(tch,min(tch+6,len(B))):
            if B[k][4]<gb: break
            if k>0 and B[k][4]>B[k][1] and B[k][4]>B[k-1][2]:
                out.append((B[k][4],gb,liq,B[k][0]+tf)); break
    return out
days=load(); res={}
for d,m0 in days.items():
    best={}
    for sd in (1,-1):
        m={k:((v[0],v[1],v[2],v[3]) if sd>0 else (-v[0],-v[2],-v[1],-v[3])) for k,v in m0.items()}
        for tf in (5,15):
            for N in (10,20):
                for e,stop,liq,t0 in setups(agg(m,tf),N,tf):
                    r=e-stop
                    if r<0.5: continue
                    for tg in ('LIQ','2R'):
                        tgt=liq if tg=='LIQ' else e+2*r
                        if tg=='LIQ' and liq-e<r: continue
                        key=(tf,N,tg)
                        if key in best and best[key][0]<=t0: continue
                        px=ex(m,e,stop,tgt,t0); best[key]=(t0,(px-e-0.5)/r,px-e-0.5)
    for k,(t0,R,p) in best.items(): res.setdefault(k,[]).append((d,R,p))
def stat(x):
    if len(x)<5: return (len(x),None,None,f"n={len(x):3d}")
    mu=st.mean(x); se=st.stdev(x)/math.sqrt(len(x)); return (len(x),mu,mu/se,f"n={len(x):3d} R={mu:+.3f} t={mu/se:+.1f}")
rows=[]
for k,v in sorted(res.items()):
    a=[r for d,r,_ in v if d<'2026']; b=[r for d,r,_ in v if '2026'<=d<'2026-11-11']; c=[r for d,r,_ in v if d>='2026-11-11']
    sa,sb,sc=stat(a),stat(b),stat(c); rows.append((k,sa,sb))
    print(f"{k[0]:2d}m N{k[1]} {k[2]:3s} | 2025 {sa[3]:24s} | 2026 {sb[3]:24s} | Nov-Dec {sc[3]}")
best=max((r for r in rows if r[1][2] is not None and r[1][0]>=30),key=lambda r:r[1][2])
print('\nchosen on 2025:',best[0],best[1][3],'-> 2026',best[2][3])
print('positive both years:',sum(1 for r in rows if r[1][1] and r[2][1] and r[1][1]>0 and r[2][1]>0),'of',len(rows))
