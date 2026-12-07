"""Lead-lag between QQQ (Nasdaq-100) and SPX at 1 minute (backlog item, 2026-12-07). If tech leads the S&P by
1-3 minutes, a sharp QQQ move not yet matched by SPX would flag the coming SPX move early.
Dukascopy 1m RTH, US500 CFD and QQQ CFD, 2025 / 2026. Measured: correlation of SPX return over the next k minutes
(k = 1, 3, 5) with the QQQ-minus-beta*SPX return over the last minute (the 'unmatched' QQQ move), and a simple trade:
when the unmatched QQQ move is in its top / bottom 1% (threshold fixed on 2025), buy / sell SPX for k minutes, 0.5 pt
cost. Lead-lag that does not beat 0.5 pt is not tradable."""
import sys,os,gzip,csv,glob,statistics as st,math
from datetime import datetime
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York'); S=sys.argv[1]
def load(sym):
    out={}
    for f in sorted(glob.glob(S+f'/duka/data/archive/dukascopy/spx_history/{sym}/*.csv.gz')):
        m={}
        for x in csv.DictReader(gzip.open(f,'rt')):
            t=datetime.fromisoformat(x['timestamp']).astimezone(NY); k=t.hour*60+t.minute
            if 570<=k<960: m[k]=float(x['Close'])
        out[os.path.basename(f)[:10]]=m
    return out
SP=load('GSPC'); QQ=load('QQQ')
rows={'2025':[],'2026':[]}
for d in sorted(SP):
    if d not in QQ or d>='2026-11-11': continue
    s,q=SP[d],QQ[d]
    for k in range(600,940):
        if not all(x in s for x in (k-1,k,k+1,k+3,k+5)) or not all(x in q for x in (k-1,k)): continue
        rs=math.log(s[k]/s[k-1]); rq=math.log(q[k]/q[k-1])
        rows[d[:4]].append((rs,rq,s[k],s[k+1]-s[k],s[k+3]-s[k],s[k+5]-s[k]))
def corr(a,b):
    ma,mb=st.mean(a),st.mean(b); sa=math.sqrt(sum((x-ma)**2 for x in a)); sb=math.sqrt(sum((y-mb)**2 for y in b))
    return sum((x-ma)*(y-mb) for x,y in zip(a,b))/(sa*sb)
r25=rows['2025']; beta=sum(a*b for a,b,*_ in r25)/sum(b*b for _,b,*_ in r25)   # SPX on QQQ, 2025
u25=sorted(rq*beta-rs for rs,rq,*_ in r25); hi=u25[int(0.99*len(u25))]; lo=u25[int(0.01*len(u25))]
print(f"beta(SPX on QQQ, 2025)={beta:.3f}; thresholds from 2025: {lo:.5f} / {hi:.5f}")
for yr in ('2025','2026'):
    R=rows[yr]; u=[rq*beta-rs for rs,rq,*_ in R]
    line=f"{yr} n={len(R)}"
    for j,kk in ((3,1),(4,3),(5,5)):
        fut=[x[j] for x in R]; c=corr(u,fut)
        tr=[(x[j] if ui>hi else -x[j])-0.5 for ui,x in zip(u,R) if ui>hi or ui<lo]
        mu=st.mean(tr); se=st.stdev(tr)/math.sqrt(len(tr))
        line+=f" | k={kk}: corr={c:+.3f} trade n={len(tr)} {mu:+.2f}pts t={mu/se:+.1f} gross={mu+0.5:+.2f}"
    print(line)
