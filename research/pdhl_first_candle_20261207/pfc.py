"""Prior-day high/low + first reversal candle (owner video 2026-12-07, abd_qima26). Mark yesterday's high and low;
on 15m: price at yesterday's low -> buy, at yesterday's high -> sell, between -> no trade. Buy: after the low is
touched wait for the first green candle, enter when a later candle breaks that candle's high (stop order), stop under
the lowest low since the touch. Sell mirrored (first red candle, break of its low).
SPX RTH, Dukascopy US500 1m 2025 / 2026 + Yahoo Nov-Dec; 15m (as in the video) and 5m. Touch 09:30-15:00 NY; the
break must come within 4 bars of the first reversal candle (else the setup is void and the next touch may set up).
Targets: 2R / 3R / MID (prior-day midpoint, needs >= 1R); exit by 15:55; 0.5 pt cost; stop order filled on 1m (the
fill minute counts the stop, not the target); earliest trade per day per variant. Choose on 2025, judge on 2026."""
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
        if q!=t0 and z[1]>=tgt: return tgt
        last=z[3]
    return last
def setup(B,m,tf,L):
    i=0
    while i<len(B):
        if B[i][0]>900: return None
        if B[i][3]<=L:
            low=B[i][3]; g=None
            for k in range(i+1 if B[i][4]<=B[i][1] else i,len(B)):
                low=min(low,B[k][3])
                if B[k][4]>B[k][1]: g=k; break
            if g is None: return None
            trig=B[g][2]+0.25
            for k in range(g+1,min(g+5,len(B))):
                fm=next((q for q in range(B[k][0],B[k][0]+tf) if q in m and m[q][1]>=trig),None)
                if fm is not None: return (trig,low,fm)
                low=min(low,B[k][3])
            i=g+5; continue
        i+=1
    return None
days=load(); ds=sorted(days); res={}
for p,d in zip(ds,ds[1:]):
    pm=days[p]; PH=max(z[1] for z in pm.values()); PL=min(z[2] for z in pm.values()); MID=(PH+PL)/2; best={}
    for sd in (1,-1):
        m={k:((v[0],v[1],v[2],v[3]) if sd>0 else (-v[0],-v[2],-v[1],-v[3])) for k,v in days[d].items()}
        L=PL if sd>0 else -PH; M=MID if sd>0 else -MID
        for tf in (5,15):
            s=setup(agg(m,tf),m,tf,L)
            if not s: continue
            e,stop,fm=s; r=e-stop
            if r<0.5: continue
            for tg in ('2R','3R','MID'):
                tgt=M if tg=='MID' else e+(2 if tg=='2R' else 3)*r
                if tg=='MID' and M-e<r: continue
                key=(tf,tg)
                if key in best and best[key][0]<=fm: continue
                px=ex(m,e,stop,tgt,fm); best[key]=(fm,(px-e-0.5)/r)
    for k,(t,R) in best.items(): res.setdefault(k,[]).append((d,R))
def stat(x):
    if len(x)<5: return (len(x),None,None,f"n={len(x):3d}")
    mu=st.mean(x); se=st.stdev(x)/math.sqrt(len(x)); return (len(x),mu,mu/se,f"n={len(x):3d} R={mu:+.3f} t={mu/se:+.1f}")
rows=[]
for k,v in sorted(res.items()):
    a=[r for d,r in v if d<'2026']; b=[r for d,r in v if '2026'<=d<'2026-11-11']; c=[r for d,r in v if d>='2026-11-11']
    sa,sb=stat(a),stat(b); rows.append((k,sa,sb))
    print(f"{k[0]:2d}m {k[1]:3s} | 2025 {sa[3]:24s} | 2026 {sb[3]:24s} | Nov-Dec {stat(c)[3]}")
best=max((r for r in rows if r[1][2] is not None and r[1][0]>=30),key=lambda r:r[1][2])
print('\nchosen on 2025:',best[0],best[1][3],'-> 2026',best[2][3])
