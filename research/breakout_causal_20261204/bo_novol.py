"""render_breakout.trades() unchanged, on Dukascopy US500 1m aggregated to 5m (volume = Dukascopy tick volume proxy)."""
import gzip, csv, glob, os, sys, math, statistics as st
from datetime import datetime, timedelta
sys.path.insert(0, sys.argv[2]); import render_breakout as rb; rb.VOL=float(sys.argv[3])
D=sys.argv[1]+'/duka/data/archive/dukascopy/spx_history/GSPC'
res=[]
for f in sorted(glob.glob(D+'/*.csv.gz')):
    m=[]
    for x in csv.DictReader(gzip.open(f,'rt')):
        t=datetime.fromisoformat(x['timestamp']); ny=t.astimezone(rb.NY); k=ny.hour*60+ny.minute
        if 570<=k<960: m.append((t,k,float(x['Open']),float(x['High']),float(x['Low']),float(x['Close']),float(x['Volume'] or 0)))
    if len(m)<300: continue
    B=[]
    for i in range(0,len(m)):
        if m[i][1]%5==0:
            g=[y for y in m[i:i+5] if y[1]<m[i][1]+5]
            B.append((g[0][0],g[0][2],max(y[3] for y in g),min(y[4] for y in g),g[-1][5],sum(y[6] for y in g)))
    tr=rb.trades(B)
    if tr: res.append((os.path.basename(f)[:10],tr))
for lab,pick in (('first/day',lambda t:t[:1]),('all',lambda t:t)):
  for y in ('2025','2026'):
    R=[x['R'] for d,t in res if d.startswith(y) for x in pick(t) if x['R'] is not None]
    m=st.mean(R); se=st.pstdev(R)/math.sqrt(len(R))
    print(f'{lab:9s} {y} n={len(R)} avgR {m:+.3f} CI[{m-1.96*se:+.3f},{m+1.96*se:+.3f}] win {100*sum(r>0 for r in R)/len(R):.0f}%')
