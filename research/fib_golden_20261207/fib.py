"""Fibonacci golden zone after a break of structure (owner video 2026-12-07, qima_app13). 5m up-trend: price breaks
the last swing high (BOS); draw the fib from the swing low before the break to the new high; when price pulls back
into the 0.618-0.79 zone and a bullish candle prints there, buy; stop under 0.79; target the high (fib 0).
Mechanised (long; short mirrored on negated prices): BOS bar k = close above the highest high of the 12 bars before
it; L = lowest low between that swing high and k; H = highest high after k until the pullback starts (the high is
frozen once a bar makes a lower high); zone = [H-0.79R, H-0.618R], R = H-L. Within 24 bars after H: the first bullish
bar whose low is inside the zone (and no close below L before) -> enter at its close; stop = H-0.79R minus 0.25
(STOP79) or L (STOP1); target = H. 5m / 15m, bars 10:00-15:00 NY, exit by 15:55, 0.5 pt cost, 1m exits, earliest
trade per day per variant. SPX Dukascopy 2025 / 2026 + Yahoo Nov-Dec."""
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
def setups(B,tf,M):
    out=[]
    for k in range(12,len(B)-2):
        if not 600<=B[k][0]<=900: continue
        prev=B[k-12:k]; sh=max(b[2] for b in prev)
        if not (B[k][4]>sh and B[k-1][4]<=sh): continue
        ih=max(range(k-12,k),key=lambda j:B[j][2]); L=min(b[3] for b in B[ih:k+1]); H=B[k][2]; j=k+1
        while j<len(B) and B[j][2]>=H: H=B[j][2]; j+=1
        R=H-L
        if R<2: continue
        z0,z1=H-0.79*R,H-0.618*R
        lim=H-0.705*R; done_lim=False
        for q in range(j,min(j+24,len(B))):
            if B[q][4]<L or B[q][0]>900: break
            if not done_lim and B[q][3]<=lim:          # LIM705: limit order at 0.705 (video 2, 2026-12-08)
                fm=next((x for x in range(B[q][0],B[q][0]+tf) if x in M and M[x][2]<=lim),None)
                if fm is not None: out.append(('LIM705',lim,z0-0.25,L,H,fm)); done_lim=True
            if z0<=B[q][3]<=z1 and B[q][4]>B[q][1]:
                out.append(('CANDLE',B[q][4],z0-0.25,L,H,B[q][0]+tf)); break
    return out
days=load(); res={}
for d,m0 in days.items():
    best={}
    for sd in (1,-1):
        m={k:((v[0],v[1],v[2],v[3]) if sd>0 else (-v[0],-v[2],-v[1],-v[3])) for k,v in m0.items()}
        for tf in (5,15):
            for ent,e,s79,L,H,t0 in setups(agg(m,tf),tf,m):
                for sv,stop in (('STOP79',s79),('STOP1',L)):
                    sv=sv if ent=='CANDLE' else ent+'-'+sv
                    r=e-stop
                    if r<0.5 or H-e<0.5: continue
                    key=(tf,sv)
                    if key in best and best[key][0]<=t0: continue
                    px=ex(m,e,stop,H,t0); best[key]=(t0,(px-e-0.5)/r,px-e>0)
    for k,(t,R,w) in best.items(): res.setdefault(k,[]).append((d,R,w))
def stat(x):
    if len(x)<5: return f"n={len(x)}"
    R=[a for a,_ in x]; mu=st.mean(R); se=st.stdev(R)/math.sqrt(len(R))
    return f"n={len(x):3d} R={mu:+.3f} t={mu/se:+.1f} win={100*sum(w for _,w in x)/len(x):.0f}%"
for k,v in sorted(res.items()):
    a=[(r,w) for d,r,w in v if d<'2026']; b=[(r,w) for d,r,w in v if '2026'<=d<'2026-11-11']; c=[(r,w) for d,r,w in v if d>='2026-11-11']
    print(f"{k[0]:2d}m {k[1]:13s} | 2025 {stat(a):34s} | 2026 {stat(b):34s} | Nov-Dec {stat(c)}")
