"""Causal box breakout on 1m data: same box/ATR/time rules as render_breakout (5m bars), but the entry is decided
minute by minute inside the breakout 5m bar: at the first 1m close beyond the box edge where the 5m bar's volume SO FAR
>= VOL * avg20 * (minutes elapsed/5) [pro-rated] -> enter at that 1m close. Stop = other box side, target 1.5x risk
from actual entry, exit at stop/target/60 min/close (checked on 1m bars). First trade per day."""
import gzip, csv, glob, os, sys, math, statistics as st
from datetime import datetime
sys.path.insert(0, sys.argv[2]); import render_breakout as rb
S=sys.argv[1]; D=S+'/duka/data/archive/dukascopy/spx_history/GSPC'; VOL=float(sys.argv[3]); FULL=sys.argv[4]=='full'
out=[]
for f in sorted(glob.glob(D+'/*.csv.gz')):
    day=os.path.basename(f)[:10]; m=[]
    for x in csv.DictReader(gzip.open(f,'rt')):
        t=datetime.fromisoformat(x['timestamp']); ny=t.astimezone(rb.NY); k=ny.hour*60+ny.minute
        if 570<=k<960: m.append((k,float(x['Open']),float(x['High']),float(x['Low']),float(x['Close']),float(x['Volume'] or 0)))
    if len(m)<300: continue
    bymin={y[0]:y for y in m}
    B=[]
    for s in range(570,960,5):
        g=[bymin[q] for q in range(s,s+5) if q in bymin]
        if g: B.append((s,g[0][1],max(y[2] for y in g),min(y[3] for y in g),g[-1][4],sum(y[5] for y in g),g))
    trade=None; i=21
    while i<len(B)-1 and not trade:
        if not (600<=B[i][0]<=900): i+=1; continue
        box=B[i-rb.N+1:i+1]; hi=max(b[2] for b in box); lo=min(b[3] for b in box)
        for j in range(i+1,min(i+1+rb.K,len(B))):
            avg=sum(b[5] for b in B[j-20:j])/20
            if not avg: break
            cum=0; hit=None
            for n,y in enumerate(B[j][6],1):
                cum+=y[5]
                if y[4]>hi or y[4]<lo:
                    need=VOL*avg*(1 if FULL else n/5)
                    if cum>=need: hit=(y, 1 if y[4]>hi else -1)
                    break
            if hit or B[j][2]>hi or B[j][3]<lo:
                break
        if hit:
            y,d=hit; e=y[4]; stop=lo if d>0 else hi; risk=abs(e-stop); tgt=e+d*1.5*risk; px=None
            for q in range(y[0]+1, min(y[0]+61, 960)):
                z=bymin.get(q)
                if not z: continue
                if (z[3]<=stop) if d>0 else (z[2]>=stop): px=stop; break
                if (z[2]>=tgt) if d>0 else (z[3]<=tgt): px=tgt; break
                last=z[4]
            if px is None: px=last
            trade=(day,d*(px-e),d*(px-e)/risk)
        i+=1
    if trade: out.append(trade)
for y in ('2025','2026'):
    p=[t[2] for t in out if t[0].startswith(y)]; pts=[t[1] for t in out if t[0].startswith(y)]
    m=st.mean(p); se=st.pstdev(p)/math.sqrt(len(p))
    print(f'VOL={VOL} {y} n={len(p)} avgR {m:+.3f} CI[{m-1.96*se:+.3f},{m+1.96*se:+.3f}] win {100*sum(x>0 for x in p)/len(p):.0f}% avg pts {st.mean(pts):+.2f}')
