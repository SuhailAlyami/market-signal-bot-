"""Earlier onset: the acceleration detector on 1m bars (backlog item, 2026-12-06). At a 1m close 10:00-15:00 NY:
close beyond the high/low of the previous 30 minutes and the bar's range >= M x the mean range of those 30 bars
(M = 2 or 3); variant +VIX: the VIX CFD 1m bar moved against the break. One signal per 10 minutes (cooldown).
Measured like the 5m version: event lift (K = 0.25% before K/2 within 30 min) and the modelled 0DTE ATM option P&L at
30 min (xopt.py model). Also: how many 5m EXPVIX signals are preceded by a 1m signal in the same direction within
the 10 minutes before (lead time)."""
import sys,os,statistics as st,math
S=sys.argv[1]; HERE=os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE,'xdir.py')).read().split('days=load(); ds=sorted(days)')[0])   # loaders, model, VX
days=load(); res={}; base={}
for d in sorted(days):
    if d not in V1D or d>='2026-11-11': continue
    m=days[d]; vx=VX.get(d,{}); yr=d[:4]; v=V1D[d]; last={}
    ks=sorted(k for k in m if 570<=k<960)
    for idx,t in enumerate(ks):
        if idx<30 or not 600<=t<=900: continue
        prev=[m[k] for k in ks[idx-30:idx]]; o,h,l,c=m[t]
        K=0.0025*c
        if t%5==4:
            for dd in (1,-1):
                bs=base.setdefault(yr,[0,0]); bs[0]+=outcome(m,t+1,c,dd,K); bs[1]+=1
        hi=max(z[1] for z in prev); lo=min(z[2] for z in prev); dd=1 if c>hi else -1 if c<lo else 0
        if not dd: continue
        mr=sum(z[1]-z[2] for z in prev)/30; vb=vx.get(t)
        vix_ok=bool(vb) and dd*(vb[3]-vb[0])<0
        e=None
        for M in (2,3):
            if (h-l)<M*mr: continue
            for nm in (f'M{M}',f'M{M}+VIX'):
                if nm.endswith('VIX') and not vix_ok: continue
                if t-last.get(nm,-99)<10: continue
                last[nm]=t
                if e is None:
                    e=outcome(m,t+1,c,dd,K); t1=min(t+31,955); z=m.get(t1-1) or m.get(t1-2)
                    pnl=(val(z[3],c,sig(c,v,t1),dd)-COST)-(val(c,c,sig(c,v,t+1),dd)+COST) if z else None
                res.setdefault((nm,yr),[]).append((e,pnl))
nd={y:len([d for d in days if d[:4]==y and d<'2026-11-11' and d in V1D]) for y in ('2025','2026')}
for nm in ('M2','M2+VIX','M3','M3+VIX'):
    line=f"{nm:7s}"
    for yr in ('2025','2026'):
        x=res.get((nm,yr),[]); br=base[yr][0]/base[yr][1]
        if len(x)<5: line+=f" | {yr} n={len(x)}"; continue
        p=sum(a for a,_ in x)/len(x); P=[b for _,b in x if b is not None]; mu=st.mean(P); se=st.stdev(P)/math.sqrt(len(P))
        line+=f" | {yr} n={len(x):4d} ({len(x)/nd[yr]:.1f}/day) prec={100*p:4.1f}% lift={p/br:.2f} opt30={mu:+.2f}pts t={mu/se:+.1f}"
    print(line)
