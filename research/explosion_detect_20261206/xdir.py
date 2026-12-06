"""Direction filters for the acceleration detector EXP (backlog item, 2026-12-06). Pre-registered filters, each must
agree with the break direction d at the signal bar close (causal):
  QQQ  QQQ's 5m close in the same bar is also beyond its own previous 12-bar high/low in direction d
  VIX  the VIX CFD 5m bar moved against d (falls on an up-break, rises on a down-break)
  DAY  the SPX close is on the d side of the 09:30 open (day trend agrees)
  PDC  the prior-day close was in the d third of the prior-day range (top third for up, bottom third for down)
Metrics as in xdet.py (event precision, lift vs base rate) plus the modelled 0DTE ATM option P&L at 30 min (xopt.py).
Success needs better precision than EXP alone AND positive option P&L in both 2025 and 2026."""
import sys,os,glob,gzip,csv,statistics as st,math,json
from datetime import datetime,timezone
S=sys.argv[1]; HERE=os.path.dirname(os.path.abspath(__file__))
src=open(os.path.join(HERE,'xopt.py')).read().split('days=load(); out={}')[0]
exec(src)                                         # load(), agg(), V1D, grank(), val(), sig(), COST
NYZ=ZoneInfo('America/New_York')
def load_sym(sym):
    out={}
    for f in sorted(glob.glob(S+f'/duka/data/archive/dukascopy/spx_history/{sym}/*.csv.gz')):
        m={}
        for x in csv.DictReader(gzip.open(f,'rt')):
            t=datetime.fromisoformat(x['timestamp']).astimezone(NYZ); k=t.hour*60+t.minute
            if 570<=k<960: m[k]=(float(x['Open']),float(x['High']),float(x['Low']),float(x['Close']))
        out[os.path.basename(f)[:10]]=m
    return out
QQ=load_sym('QQQ'); VX=load_sym('VIX')
def outcome(m,t0,c,d,K):
    up,dn=(c+K,c-K/2) if d>0 else (c-K,c+K/2)
    for q in range(t0,min(t0+30,956)):
        z=m.get(q)
        if not z: continue
        if (z[2]<=dn) if d>0 else (z[1]>=dn): return False
        if (z[1]>=up) if d>0 else (z[2]<=up): return True
    return False
days=load(); ds=sorted(days); res={}; base={}
for p,d in zip(ds,ds[1:]):
    if d not in V1D or d>='2026-11-11': continue
    m=days[d]; B=agg(m,5); yr=d[:4]; v=V1D[d]; pm=days[p]
    PH=max(z[1] for z in pm.values()); PL=min(z[2] for z in pm.values()); PC=pm[max(pm)][3]
    loc=(PC-PL)/(PH-PL) if PH>PL else 0.5
    QB={b[0]:b for b in agg(QQ.get(d,{}),5)}; QL=agg(QQ.get(d,{}),5); VB={b[0]:b for b in agg(VX.get(d,{}),5)}
    op=m.get(570,(None,))[0]
    for i in range(12,len(B)):
        t,o,h,l,c=B[i]
        if not 600<=t<=900: continue
        K=0.0025*c
        for dd in (1,-1):
            bs=base.setdefault(yr,[0,0]); bs[0]+=outcome(m,t+5,c,dd,K); bs[1]+=1
        hi=max(b[2] for b in B[i-12:i]); lo=min(b[3] for b in B[i-12:i])
        dd=1 if c>hi else -1 if c<lo else 0
        if not dd or (h-l)<2*st.mean(b[2]-b[3] for b in B[i-12:i]): continue
        f={'EXP'}
        qi=[j for j,b in enumerate(QL) if b[0]==t]
        if qi and qi[0]>=12:
            j=qi[0]; qh=max(b[2] for b in QL[j-12:j]); ql=min(b[3] for b in QL[j-12:j])
            if (QL[j][4]>qh) if dd>0 else (QL[j][4]<ql): f.add('QQQ')
        vb=VB.get(t)
        if vb and dd*(vb[4]-vb[1])<0: f.add('VIX')
        if op and dd*(c-op)>0: f.add('DAY')
        if (loc>2/3) if dd>0 else (loc<1/3): f.add('PDC')
        e=outcome(m,t+5,c,dd,K); t0=t+5; t1=min(t0+30,955); z=m.get(t1-1) or m.get(t1-2)
        pnl=None
        if z: pnl=(val(z[3],c,sig(c,v,t1),dd)-COST)-(val(c,c,sig(c,v,t0),dd)+COST)
        for k in f: res.setdefault((k,yr),[]).append((e,pnl))
for k in ('EXP','QQQ','VIX','DAY','PDC'):
    line=f"{k:4s}"
    for yr in ('2025','2026'):
        x=res.get((k,yr),[]); br=base[yr][0]/base[yr][1]
        if len(x)<5: line+=f" | {yr} n={len(x)}"; continue
        p=sum(a for a,_ in x)/len(x); P=[b for _,b in x if b is not None]; mu=st.mean(P); se=st.stdev(P)/math.sqrt(len(P))
        line+=f" | {yr} n={len(x):3d} prec={100*p:4.1f}% lift={p/br:.2f} opt30={mu:+.2f}pts t={mu/se:+.1f}"
    print(line)
