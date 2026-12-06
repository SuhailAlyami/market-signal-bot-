"""Early detection of intraday price explosions (owner focus 2026-12-06). Event-based, causal, 1m resolution.
Event at a 5m bar close (10:00-15:00 NY) in direction d: within the next 30 min price reaches close + d*K before it
reaches close - d*K/2 (K = 0.25% of price, ~15-17 pts: a move that pays a 0DTE call/put bought at that close).
Base rate = share of all bar closes (both directions) that are events. Detectors (pre-registered, decided at the close
of the bar, only past data):
  BRK   close beyond the high/low of the previous 12 bars (60 min), direction = break side
  EXP   BRK and the bar's range >= 2x the mean range of the previous 12 bars (acceleration)
  CMP   BRK and the previous 12-bar range <= 0.6x the mean 12-bar range of the previous 5 sessions (squeeze release)
  EXPL  EXP on days with prior-day GEX rank < 1/2 (explosion-prone days)
  CMPL  CMP on days with prior-day GEX rank < 1/2
Metrics: signals/day, precision P(event in signal direction), lift = precision / base rate, and the R of the implied
trade (+2 if event, -1 if the adverse K/2 comes first, else close-to-close at 30 min / (K/2)), after 0.5 pt cost.
Choose on 2025 by lift (>= 20 signals), judge once on 2026. Dukascopy US500 1m."""
import sys,os,csv,bisect,statistics as st,math
S=sys.argv[1]; sys.argv=['x',S]
R0=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(R0,'liquidity_run_20261205','lrun.py')).read().split('days=load()')[0])
G=sorted((r['date'],float(r['gex'])) for r in csv.DictReader(open(os.path.join(S,'DIX.csv')))); GD=[g[0] for g in G]
def grank(d):
    i=bisect.bisect_left(GD,d)-1
    if i<251: return None
    w=[g for _,g in G[i-251:i+1]]; return sum(x<w[-1] for x in w)/len(w)
def outcome(m,t0,c,d,K):
    up,dn=(c+K,c-K/2) if d>0 else (c-K,c+K/2); last=c
    for q in range(t0,min(t0+30,956)):
        z=m.get(q)
        if not z: continue
        if (z[2]<=dn) if d>0 else (z[1]>=dn): return False,-1.0-0.5/(K/2)
        if (z[1]>=up) if d>0 else (z[2]<=up): return True,2.0-0.5/(K/2)
        last=z[3]
    return False,(d*(last-c)-0.5)/(K/2)
days=load(); ds=sorted(days); hist=[]; out={}; base={}
for d in ds:
    m=days[d]; B=agg(m,5); rk=grank(d); yr=d[:4] if d<'2026-11-11' else 'NovDec'
    rngs=[max(b[2] for b in B[i-12:i])-min(b[3] for b in B[i-12:i]) for i in range(12,len(B))]
    ref=st.mean(hist[-5:]) if len(hist)>=5 else None
    for i in range(12,len(B)):
        t,o,h,l,c=B[i]
        if not 600<=t<=900: continue
        K=0.0025*c; t0=t+5
        for dd in (1,-1):
            e,_=outcome(m,t0,c,dd,K); bs=base.setdefault(yr,[0,0]); bs[0]+=e; bs[1]+=1
        hi=max(b[2] for b in B[i-12:i]); lo=min(b[3] for b in B[i-12:i])
        dd=1 if c>hi else -1 if c<lo else 0
        if not dd: continue
        sig={'BRK'}
        if (h-l)>=2*st.mean(b[2]-b[3] for b in B[i-12:i]): sig.add('EXP')
        if ref and (hi-lo)<=0.6*ref: sig.add('CMP')
        if rk is not None and rk<0.5:
            if 'EXP' in sig: sig.add('EXPL')
            if 'CMP' in sig: sig.add('CMPL')
        e,R=outcome(m,t0,c,dd,K)
        for s in sig: out.setdefault((s,yr),[]).append((d,e,R))
    hist.append(st.mean(rngs) if rngs else 0)
nd={yr:len({d for d in ds if (d[:4] if d<'2026-11-11' else 'NovDec')==yr}) for yr in ('2025','2026','NovDec')}
print('base rate (event per bar close per direction):',{y:f"{100*v[0]/v[1]:.1f}%" for y,v in base.items()})
rows={}
for s in ('BRK','EXP','CMP','EXPL','CMPL'):
    line=f"{s:5s}"
    for yr in ('2025','2026','NovDec'):
        v=out.get((s,yr),[]); br=base[yr][0]/base[yr][1]
        if len(v)<5: line+=f" | {yr} n={len(v)}"; continue
        p=sum(x[1] for x in v)/len(v); R=[x[2] for x in v]; mu=st.mean(R); se=st.stdev(R)/math.sqrt(len(R))
        rows[(s,yr)]=(len(v),p/br,mu,mu/se)
        line+=f" | {yr} n={len(v):4d} ({len(v)/nd[yr]:.1f}/day) prec={100*p:4.1f}% lift={p/br:.2f} R={mu:+.3f} t={mu/se:+.1f}"
    print(line)
best=max((s for s in ('BRK','EXP','CMP','EXPL','CMPL') if rows.get((s,'2025')) and rows[(s,'2025')][0]>=20),key=lambda s:rows[(s,'2025')][1])
print('\nchosen on 2025 by lift:',best,'2025',rows[(best,'2025')],'-> 2026',rows.get((best,'2026')))
