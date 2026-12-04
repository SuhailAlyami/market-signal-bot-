"""TikTok 'engulfing after liquidity sweep' (owner video 2026-12-04): bullish = bar j makes a new low below the lowest
low of the previous L bars (sweep) AND closes above the previous bar's high (engulfing body close). Bearish mirror.
Entry: (a) next bar open, or (b) limit at the engulfing bar's 50% ('support from the engulfing candle') within 6 bars.
Stop: beyond bar j extreme. Target: R_T x risk. Exit after H bars or 15:55. Dukascopy US500, bars of TF minutes, 10:00-15:00."""
import gzip, csv, glob, os, sys, math, statistics as st
from datetime import datetime
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York'); S=sys.argv[1]; TF=int(sys.argv[2]); L=int(sys.argv[3]); RT=float(sys.argv[4]); MODE=sys.argv[5]
H=max(1,60//TF)
res=[]
for f in sorted(glob.glob(S+'/duka/data/archive/dukascopy/spx_history/GSPC/*.csv.gz')):
    d=os.path.basename(f)[:10]; m={}
    for x in csv.DictReader(gzip.open(f,'rt')):
        t=datetime.fromisoformat(x['timestamp']).astimezone(NY); k=t.hour*60+t.minute
        if 570<=k<960: m[k]=(float(x['Open']),float(x['High']),float(x['Low']),float(x['Close']))
    if len(m)<370: continue
    B=[]
    for s in range(570,960,TF):
        g=[m[q] for q in range(s,s+TF) if q in m]
        if g: B.append((s,g[0][0],max(y[1] for y in g),min(y[2] for y in g),g[-1][3]))
    j=L; 
    while j<len(B)-1:
        t,o,h,l,c=B[j]
        if not 600<=t<=900: j+=1; continue
        prv=B[j-L:j]; pl=min(b[3] for b in prv); ph=max(b[2] for b in prv); p=B[j-1]
        d_=1 if (l<pl and c>p[2] and c>o) else -1 if (h>ph and c<p[3] and c<o) else 0
        if not d_: j+=1; continue
        stop=l if d_>0 else h
        if MODE=='next':
            e=B[j+1][1]; k0=j+1
        else:
            e=(h+l)/2; k0=None
            for k in range(j+1,min(j+7,len(B))):
                if (B[k][3]<=e) if d_>0 else (B[k][2]>=e): k0=k; break
            if k0 is None: j+=1; continue
        risk=abs(e-stop)
        if risk<=0.5 or (e-stop)*d_<=0: j+=1; continue
        tgt=e+d_*RT*risk; px=None
        for k in range(k0,min(k0+H,len(B))):
            b=B[k]
            if (b[3]<=stop) if d_>0 else (b[2]>=stop): px=stop; break
            if k>k0 or MODE=='next':
                if (b[2]>=tgt) if d_>0 else (b[3]<=tgt): px=tgt; break
            last=b[4]; kk=k
        if px is None: px=last
        res.append((d,d_*(px-e)/risk,d_*(px-e)-0.5))
        j=k0+H
for y in ('2025','2026'):
    R=[r[1] for r in res if r[0].startswith(y)]; P=[r[2] for r in res if r[0].startswith(y)]
    m_=st.mean(R); se=st.pstdev(R)/math.sqrt(len(R))
    print(f'TF={TF} L={L} RT={RT} {MODE:5s} {y} n={len(R)} avgR {m_:+.3f} CI[{m_-1.96*se:+.3f},{m_+1.96*se:+.3f}] win {100*sum(r>0 for r in R)/len(R):.0f}% pts {st.mean(P):+.2f}')
