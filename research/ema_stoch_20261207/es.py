"""EMA 50/150 trend + pullback + stochastic cross scalp (owner video 2026-12-07, bat.trading, forex, claims 99.3%).
Long: EMA50 > EMA150, a bar's low touches the EMA50 (pullback), then within 5 bars the stochastic %K (length L,
no smoothing) crosses up through 20 while the close is above EMA150: enter at that close, stop under the lowest low
of the last 10 bars, target 1.5R; exit by 15:55. Short mirrored. EMAs warm up on the prior session's bars.
1m and 5m, L = 5 / 14 (4 variants), signals 10:00-15:00 NY, 0.5 pt cost, 1m exits, every signal (no overlap: next
signal only after the previous exit). SPX Dukascopy 2025 / 2026 + Yahoo Nov-Dec."""
import sys,os,statistics as st,math
S=sys.argv[1]; sys.argv=['x',S]
R0=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(R0,'liquidity_run_20261205','lrun.py')).read().split('days=load()')[0])
def ema(x,n):
    a=2/(n+1); out=[]; e=x[0]
    for v in x: e=a*v+(1-a)*e; out.append(e)
    return out
def ex(m,sd,e,stop,tgt,t0):
    last=e
    for q in range(t0,956):
        z=m.get(q)
        if not z: continue
        if (z[2]<=stop) if sd>0 else (z[1]>=stop): return stop,q
        if (z[1]>=tgt) if sd>0 else (z[2]<=tgt): return tgt,q
        last=z[3]
    return last,955
days=load(); ds=sorted(days); res={}
for p,d in zip(ds,ds[1:]):
    m=days[d]
    for tf in (1,5):
        P=agg(days[p],tf); B=agg(m,tf); A=P+B; off=len(P)
        cl=[b[4] for b in A]; e50=ema(cl,50); e150=ema(cl,150)
        for L in (5,14):
            K=[None]*len(A)
            for i in range(L-1,len(A)):
                hh=max(b[2] for b in A[i-L+1:i+1]); ll=min(b[3] for b in A[i-L+1:i+1])
                K[i]=100*(A[i][4]-ll)/(hh-ll) if hh>ll else 50
            busy=0; touch={1:-99,-1:-99}
            for i in range(off+1,len(A)):
                t,o,h,l,c=A[i]
                for sd in (1,-1):
                    if sd*(e50[i]-e150[i])>0 and ((l<=e50[i]) if sd>0 else (h>=e50[i])): touch[sd]=i
                if not 600<=t<=900 or t<busy: continue
                for sd in (1,-1):
                    if i-touch[sd]>5 or sd*(e50[i]-e150[i])<=0 or sd*(c-e150[i])<=0: continue
                    cross=(K[i-1]<20<=K[i]) if sd>0 else (K[i-1]>80>=K[i])
                    if not cross: continue
                    stop=min(b[3] for b in A[i-9:i+1]) if sd>0 else max(b[2] for b in A[i-9:i+1]); r=abs(c-stop)
                    if r<0.5: continue
                    px,q=ex(m,sd,c,stop,c+sd*1.5*r,t+tf); busy=q+1
                    res.setdefault((tf,L),[]).append((d,(sd*(px-c)-0.5)/r,sd*(px-c)>0)); break
def stat(x):
    if len(x)<5: return f"n={len(x)}"
    R=[a for a,_ in x]; mu=st.mean(R); se=st.stdev(R)/math.sqrt(len(R))
    return f"n={len(x):4d} R={mu:+.3f} t={mu/se:+.1f} win={100*sum(w for _,w in x)/len(x):.0f}%"
for k,v in sorted(res.items()):
    a=[(r,w) for d,r,w in v if d<'2026']; b=[(r,w) for d,r,w in v if '2026'<=d<'2026-11-11']; c=[(r,w) for d,r,w in v if d>='2026-11-11']
    print(f"{k[0]}m L{k[1]:2d} | 2025 {stat(a):34s} | 2026 {stat(b):34s} | Nov-Dec {stat(c)}")
