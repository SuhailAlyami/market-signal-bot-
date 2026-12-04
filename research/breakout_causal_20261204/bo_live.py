"""Breakout alert as a person can trade it: the alert arrives after bar j closes, so entry = close of bar j (not the box
edge). Same stop/target levels as the alert; exit at stop/target/12 bars/close. Dukascopy US500 5m, volume = tick proxy.
Also an option estimate: buy the ATM (nearest 5) 0DTE option at entry, sell at exit, Black-Scholes with
s = K*VIX1D/0.7979 * sqrt(minutes_left/330) (K = 0.0367 from 2 real IBKR quotes), 0.3 pt spread cost each side total."""
import gzip, csv, glob, os, sys, math, json, statistics as st
from datetime import datetime, timezone
sys.path.insert(0, sys.argv[2]); import render_breakout as rb
S=sys.argv[1]; D=S+'/duka/data/archive/dukascopy/spx_history/GSPC'; KC=0.0367
N_=lambda x: 0.5*(1+math.erf(x/math.sqrt(2)))
def call(S0,X,s): d1=(math.log(S0/X)+s*s/2)/s; return S0*N_(d1)-X*N_(d1-s)
def opt(d,S0,X,s): return call(S0,X,s) if d>0 else call(S0,X,s)-S0+X
r=json.load(open(S+'/data/vix1d_1h.json'))['chart']['result'][0]
v1={}
for t,c in zip(r['timestamp'],r['indicators']['quote'][0]['close']):
    if c: x=datetime.fromtimestamp(t,timezone.utc).astimezone(rb.NY); v1[(x.date().isoformat(),x.hour)]=c
res=[]
for f in sorted(glob.glob(D+'/*.csv.gz')):
    day=os.path.basename(f)[:10]; m=[]
    for x in csv.DictReader(gzip.open(f,'rt')):
        t=datetime.fromisoformat(x['timestamp']); ny=t.astimezone(rb.NY); k=ny.hour*60+ny.minute
        if 570<=k<960: m.append((t,k,float(x['Open']),float(x['High']),float(x['Low']),float(x['Close']),float(x['Volume'] or 0)))
    if len(m)<300: continue
    B=[]
    for i in range(len(m)):
        if m[i][1]%5==0:
            g=[y for y in m[i:i+5] if y[1]<m[i][1]+5]
            B.append((g[0][0],g[0][2],max(y[3] for y in g),min(y[4] for y in g),g[-1][5],sum(y[6] for y in g)))
    idx={b[0]:n for n,b in enumerate(B)}
    for tr in rb.trades(B)[:1]:                      # live: first alert of the day only
        j=idx[tr['entry_t']]; d=tr['d']; e=B[j][4]; stop,tgt=tr['stop'],tr['tgt']
        if (e-stop)*d<=0: continue                   # closed beyond stop already: no trade
        k=j; px=None
        while px is None:
            k+=1
            if k>=len(B) or k>j+rb.H: k-=1; px=B[k][4]; break
            if (B[k][3]<=stop) if d>0 else (B[k][2]>=stop): px=stop
            elif (B[k][2]>=tgt) if d>0 else (B[k][3]<=tgt): px=tgt
        pts=d*(px-e)
        nyj=B[j][0].astimezone(rb.NY); v=v1.get((day,nyj.hour)) or v1.get((day,nyj.hour-1))
        o=None
        if v:
            t0=nyj.hour*60+nyj.minute+5; t1=min(B[k][0].astimezone(rb.NY).hour*60+B[k][0].astimezone(rb.NY).minute+5,959)
            X=round(e/5)*5; s0=KC*v/100/0.7979*math.sqrt(max(960-t0,1)/330); s1=KC*v/100/0.7979*math.sqrt(max(960-t1,0.5)/330)
            o=opt(d,px,X,s1)-opt(d,e,X,s0)-0.3; o=(o, opt(d,e,X,s0))
        res.append((day,pts,o))
for y in ('2025','2026'):
    p=[x[1] for x in res if x[0].startswith(y)]; m=st.mean(p); se=st.pstdev(p)/math.sqrt(len(p))
    print(f'{y} SPX pts n={len(p)} avg {m:+.2f} CI[{m-1.96*se:+.2f},{m+1.96*se:+.2f}] win {100*sum(x>0 for x in p)/len(p):.0f}%')
    o=[x[2] for x in res if x[0].startswith(y) and x[2]]; q=[a for a,b in o]; m=st.mean(q); se=st.pstdev(q)/math.sqrt(len(q))
    print(f'{y} option est n={len(q)} avg {m:+.2f} pts CI[{m-1.96*se:+.2f},{m+1.96*se:+.2f}] win {100*sum(x>0 for x in q)/len(q):.0f}%  avg premium {st.mean(b for a,b in o):.1f}  return/premium {100*sum(q)/sum(b for a,b in o):+.0f}%')
