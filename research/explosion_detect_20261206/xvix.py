"""VIX-led early warning (explosion focus, 2026-12-07): can a VIX shock flag the SPX explosion BEFORE SPX breaks out
(earlier than EXPVIX, before option premiums inflate)? At a 5m bar close 10:00-15:00 NY:
  VIX shock: |VIX CFD 5m change| >= M x the mean |5m change| of the previous 12 bars (M = 2 or 3);
  direction d = opposite of the VIX move (VIX up -> SPX down).
  PRE: SPX close still inside its previous 12-bar range (no breakout yet); ANY: no condition on SPX.
One signal per 30 min. Metrics as xdir.py: event lift (K = 0.25% before K/2 within 30 min) and modelled 0DTE ATM
option P&L at 30 min. 4 variants; choose on 2025, judge on 2026."""
import sys,os,statistics as st,math
S=sys.argv[1]; HERE=os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE,'xdir.py')).read().split('days=load(); ds=sorted(days)')[0])
days=load(); res={}; base={}
for d in sorted(days):
    if d not in V1D or d>='2026-11-11': continue
    m=days[d]; B=agg(m,5); VB={b[0]:b for b in agg(VX.get(d,{}),5)}; yr=d[:4]; v=V1D[d]; last={}
    for i in range(12,len(B)):
        t,o,h,l,c=B[i]
        if not 600<=t<=900: continue
        K=0.0025*c
        for dd in (1,-1):
            bs=base.setdefault(yr,[0,0]); bs[0]+=outcome(m,t+5,c,dd,K); bs[1]+=1
        vs=[VB.get(B[j][0]) for j in range(i-12,i+1)]
        if any(x is None for x in vs): continue
        ch=[x[4]-x[1] for x in vs]; mabs=sum(abs(x) for x in ch[:-1])/12
        if mabs<=0 or ch[-1]==0: continue
        dd=-1 if ch[-1]>0 else 1
        hi=max(b[2] for b in B[i-12:i]); lo=min(b[3] for b in B[i-12:i]); inside=lo<=c<=hi
        e=None
        for M in (2,3):
            if abs(ch[-1])<M*mabs: continue
            for nm in (f'M{M}-ANY',f'M{M}-PRE'):
                if nm.endswith('PRE') and not inside: continue
                if t-last.get(nm,-99)<30: continue
                last[nm]=t
                if e is None:
                    e=outcome(m,t+5,c,dd,K); t0=t+5; t1=min(t0+30,955); z=m.get(t1-1) or m.get(t1-2)
                    pnl=(val(z[3],c,sig(c,v,t1),dd)-COST)-(val(c,c,sig(c,v,t0),dd)+COST) if z else None
                res.setdefault((nm,yr),[]).append((e,pnl))
for nm in ('M2-ANY','M2-PRE','M3-ANY','M3-PRE'):
    line=f"{nm:7s}"
    for yr in ('2025','2026'):
        x=res.get((nm,yr),[]); br=base[yr][0]/base[yr][1]
        if len(x)<5: line+=f" | {yr} n={len(x)}"; continue
        p=sum(a for a,_ in x)/len(x); P=[b for _,b in x if b is not None]; mu=st.mean(P); se=st.stdev(P)/math.sqrt(len(P))
        line+=f" | {yr} n={len(x):4d} prec={100*p:4.1f}% lift={p/br:.2f} opt30={mu:+.2f}pts t={mu/se:+.1f}"
    print(line)
