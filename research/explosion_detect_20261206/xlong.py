"""EXPVIX on 13 untouched years (2012-2024), the frozen rule exactly (research/forward_shadow/rules.py expvix) except
for the data: Dukascopy US500 and VIX CFD 5m bid (research/data_long_5m on branch data/long-5m), RTH 09:30-16:00 NY.
Pre-registered before looking at these years (2026-12-07). Reported per year:
  - signals, event lift (K = 0.25% before K/2 within 30 min; on 5m bars a bar touching both counts as a loss) vs the
    base rate of all 10:00-15:00 bar closes (both directions) -> model-free detection check;
  - modelled 0DTE ATM option P&L at 30 min (rules.opt_value). VIX1D did not exist before 2023: IV = VIX CFD at 09:30
    x RATIO, RATIO = median(VIX1D open / VIX CFD 09:30) on 2025 = 0.614 (n=214; pricing scale only, it does not select signals).
Verdict rule (fixed now): EXPVIX passes the long test if the option P&L is positive in >= 9 of 13 years AND the
pooled mean is > 0 with t >= 2; otherwise it fails and the live alert is switched off."""
import sys,os,gzip,csv,glob,statistics as st,math
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.join(HERE,'..','forward_shadow'))
import rules
NY=ZoneInfo('America/New_York'); D=sys.argv[1]; RATIO=float(sys.argv[2])
def load(prefix):
    out={}
    for f in sorted(glob.glob(os.path.join(D,f'{prefix}_m5_*.csv.gz'))):
        for x in csv.DictReader(gzip.open(f,'rt')):
            t=datetime.fromtimestamp(int(x['timestamp'])/1000,timezone.utc).astimezone(NY); k=t.hour*60+t.minute
            o,h,l,c=(float(x[i]) for i in ('open','high','low','close'))
            if 570<=k<960 and not (o==h==l==c): out.setdefault(t.date().isoformat(),{})[k]=(o,h,l,c)
    return out
SPX=load('usa500idxusd'); VIX=load('volidxusd')
def event(B,i,d,K):
    c=B[i][4]; up,dn=(c+K,c-K/2) if d>0 else (c-K,c+K/2)
    for b in B[i+1:i+7]:
        hit_dn=(b[3]<=dn) if d>0 else (b[2]>=dn); hit_up=(b[2]>=up) if d>0 else (b[3]<=up)
        if hit_dn: return False
        if hit_up: return True
    return False
res={}
for d in sorted(SPX):
    m=SPX[d]; v=VIX.get(d,{})
    if len(m)<70 or len(v)<60 or 570 not in v: continue
    B=rules.agg(m,570,960,5); yr=d[:4]; iv=v[570][0]*RATIO
    r=res.setdefault(yr,{'base':[0,0],'ev':[],'pnl':[]})
    for i in range(12,len(B)-6):
        if not 600<=B[i][0]<=900: continue
        K=0.0025*B[i][4]
        for dd in (1,-1): r['base'][0]+=event(B,i,dd,K); r['base'][1]+=1
    mm={k:(a,b,c_,e) for k,(a,b,c_,e) in m.items()}
    # minute-dict view expected by rules.expvix: expand each 5m bar to its start minute + close minute
    m1={}; v1={}
    for k,(o,h,l,c) in m.items():
        m1[k]=(o,h,l,c); m1[k+4]=(c,c,c,c)
    for k,(o,h,l,c) in v.items():
        v1[k]=(o,h,l,c); v1[k+4]=(c,c,c,c)
    for t in rules.expvix(d,m1,v1,iv):
        k=int((datetime.fromisoformat(d+'T00:00').hour)); 
        i=next((j for j,b in enumerate(B) if abs(b[4]-t['entry'])<1e-9 and 600<=b[0]<=900),None)
        if i is not None and i<len(B)-6: r['ev'].append(event(B,i,t['side'],0.0025*t['entry']))
        r['pnl'].append(t['points'])
allp=[]; pos=0
print('year  signals  lift   opt30 pts (t)')
for yr in sorted(res):
    r=res[yr]; br=r['base'][0]/max(1,r['base'][1]); n=len(r['pnl'])
    if n<5: print(yr,n); continue
    p=sum(r['ev'])/max(1,len(r['ev'])); mu=st.mean(r['pnl']); se=st.stdev(r['pnl'])/math.sqrt(n); allp+=r['pnl']; pos+=mu>0
    print(f"{yr}  {n:5d}  {p/br if br else 0:5.2f}  {mu:+6.2f} ({mu/se:+.1f})")
mu=st.mean(allp); se=st.stdev(allp)/math.sqrt(len(allp))
print(f"\npooled 2012-2024: n={len(allp)} opt30={mu:+.2f} pts t={mu/se:+.2f}; positive years {pos}/{len(res)}")
print('VERDICT:', 'PASS' if pos>=9 and mu>0 and mu/se>=2 else 'FAIL')
