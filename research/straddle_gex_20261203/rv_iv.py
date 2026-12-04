"""Buy the 10:30 ATM 0DTE straddle (price K*S*VIX1D/100, K=0.0367 from 2 real IBKR quotes, 1 pt cost) when first-hour
realized vol (1m, 09:31-10:30, Dukascopy) is high relative to VIX1D. Ratio q = RV_annualized / VIX1D.
Thresholds chosen on 2025 only; 2026 is the test."""
import gzip, csv, glob, os, sys, math, json, statistics as st
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York'); S=sys.argv[1]; K=0.0367
r=json.load(open(S+'/data/vix1d_1h.json'))['chart']['result'][0]; v1={}
for t,c in zip(r['timestamp'],r['indicators']['quote'][0]['close']):
    if c: x=datetime.fromtimestamp(t,timezone.utc).astimezone(NY); v1[(x.date().isoformat(),x.hour*60+x.minute)]=c
rows=[]
for f in sorted(glob.glob(S+'/duka/data/archive/dukascopy/spx_history/GSPC/*.csv.gz')):
    d=os.path.basename(f)[:10]; m={}
    for x in csv.DictReader(gzip.open(f,'rt')):
        t=datetime.fromisoformat(x['timestamp']).astimezone(NY); m[t.hour*60+t.minute]=float(x['Close'])
    v=v1.get((d,570))
    if not v or 630 not in m or 959 not in m or 570 not in m: continue
    pr=[m[k] for k in range(570,631) if k in m]
    rets=[math.log(b/a) for a,b in zip(pr,pr[1:])]
    rv=math.sqrt(sum(x*x for x in rets)/len(rets)*390*252)*100
    s0=m[630]; strad=K*s0*v/100
    rows.append((d,rv/v,abs(m[959]-s0)-strad-1.0))
for y in ('2025','2026'):
    xs=[r for r in rows if r[0].startswith(y)]
    qs=sorted(r[1] for r in xs)
    print(y,'n',len(xs),'q median %.2f'%qs[len(qs)//2])
    for lo in (0,1.0,1.25,1.5,2.0):
        p=[r[2] for r in xs if r[1]>=lo]
        if len(p)<5: continue
        mm=st.mean(p); se=st.pstdev(p)/math.sqrt(len(p))
        print(f'   q>={lo:4.2f} n={len(p):3d} avg {mm:+6.2f} CI[{mm-1.96*se:+6.2f},{mm+1.96*se:+6.2f}] win {100*sum(x>0 for x in p)/len(p):.0f}%')
