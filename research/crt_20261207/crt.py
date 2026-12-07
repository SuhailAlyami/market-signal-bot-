"""Candle Range Theory on 4H (owner video 2026-12-07, abd_qima34): candle 2 takes the liquidity below candle 1's low
(wick under it) and closes back inside candle 1's range -> its low is 'protected', the target is candle 1's high
(or its midpoint). Mirror for highs. Data: Dukascopy US500 CFD 15m bid, 24h, 2024-12..2026-12-05
(research/data_us500_24h), 4H candles on the New York grid (18, 22, 02, 06, 10, 14) and 1H as a variant.
Entry at candle 2's close, stop = candle 2's extreme, target HIGH (candle 1's far side) or MID (its midpoint, needs
>= 0.5R), resolved on the following 15m bars for up to 2 more candles; 0.5 pt cost; one trade at a time.
Split: 2025 vs 2026. 4 variants."""
import sys,os,gzip,csv,statistics as st,math
from datetime import datetime,timezone,timedelta
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York'); R0=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B15=[]
for x in csv.DictReader(gzip.open(os.path.join(R0,'data_us500_24h','us500_m15_bid.csv.gz'),'rt')):
    o,h,l,c=(float(x[k]) for k in ('open','high','low','close'))
    if o==h==l==c: continue
    B15.append((datetime.fromtimestamp(int(x['timestamp'])/1000,timezone.utc).astimezone(NY),o,h,l,c))
def key(t,hours):
    if hours==1: return t.replace(minute=0,second=0)
    base=t.replace(minute=0,second=0)-timedelta(hours=(t.hour-18)%4); return base
res={}
for hours in (4,1):
    C={}
    for b in B15:
        if b[0].hour==17: continue
        C.setdefault(key(b[0],hours),[]).append(b)
    ks=sorted(C); busy=None
    for i in range(1,len(ks)-1):
        c1=C[ks[i-1]]; c2=C[ks[i]]
        H1=max(b[2] for b in c1); L1=min(b[3] for b in c1); H2=max(b[2] for b in c2); L2=min(b[3] for b in c2); cl=c2[-1][4]
        if busy and ks[i]<busy: continue
        for sd in (1,-1):
            if not ((L2<L1 and L1<cl<H1) if sd>0 else (H2>H1 and L1<cl<H1)): continue
            stop=L2 if sd>0 else H2; r=abs(cl-stop)
            if r<0.5: continue
            for tg in ('HIGH','MID'):
                tgt=(H1 if sd>0 else L1) if tg=='HIGH' else (H1+L1)/2
                if sd*(tgt-cl)<0.5*r: continue
                rest=[b for k in ks[i+1:i+3] for b in C[k]]; px=rest[-1][4] if rest else cl
                for b in rest:
                    if (b[3]<=stop) if sd>0 else (b[2]>=stop): px=stop; break
                    if (b[2]>=tgt) if sd>0 else (b[3]<=tgt): px=tgt; break
                res.setdefault((hours,tg),[]).append((ks[i].year,(sd*(px-cl)-0.5)/r))
            busy=ks[min(i+3,len(ks)-1)]; break
def stat(x):
    if len(x)<5: return f"n={len(x)}"
    mu=st.mean(x); se=st.stdev(x)/math.sqrt(len(x)); return f"n={len(x):4d} R={mu:+.3f} t={mu/se:+.1f} win={100*sum(v>0 for v in x)/len(x):.0f}%"
for k,v in sorted(res.items()):
    print(f"{k[0]}H {k[1]:4s} | 2025 {stat([r for y,r in v if y==2025]):34s} | 2026 {stat([r for y,r in v if y==2026])}")
