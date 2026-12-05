"""4H candles aligned to the Globex/Asia open (18:00 NY): 18-22, 22-02, 02-06, 06-10, 10-14, 14-17. ES=F (Yahoo).
Same rule as h4open.py: bias = previous 4H candle colour; inside the current 4H candle, price beyond the 4H open in the
'discount' side, sweep, then a close beyond the high/low of the SB bars before the extreme -> enter at that close;
stop = extreme; target RT x risk; exit at target/stop or at the end of the NEXT 4H candle. Bars: 15m (60 days) or 1h (2y).
Also MODE=asia: bias = the 18-22 Asia candle only, traded inside the 06-10 and 10-14 candles."""
import json, sys, math, statistics as st
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York'); S=sys.argv[1]; F=sys.argv[2]; RT=float(sys.argv[3]); SB=int(sys.argv[4]); MODE=sys.argv[5]
r=json.load(open(S+'/data/'+F))['chart']['result'][0]; q=r['indicators']['quote'][0]
bars=[(datetime.fromtimestamp(t,timezone.utc).astimezone(NY),q['open'][i],q['high'][i],q['low'][i],q['close'][i]) for i,t in enumerate(r['timestamp']) if None not in (q['open'][i],q['high'][i],q['low'][i],q['close'][i])]
def key(t):  # 4H candle start (NY) for bar time t; trading day starts 18:00
    h=t.hour
    starts=[18,22,2,6,10,14]
    if h>=18 and h<22: s=18
    elif h>=22 or h<2: s=22
    elif h<6: s=2
    elif h<10: s=6
    elif h<14: s=10
    else: s=14
    base=t.replace(hour=s,minute=0,second=0,microsecond=0)
    if s==22 and h<2: base-=timedelta(days=1)
    return base
C={}
for b in bars:
    if b[0].hour==17: continue
    C.setdefault(key(b[0]),[]).append(b)
ks=sorted(C); res=[]
def candle(bs): return (bs[0][1],max(x[2] for x in bs),min(x[3] for x in bs),bs[-1][4])
for i in range(1,len(ks)-1):
    k=ks[i]; B=C[k]
    if MODE=='asia':
        if k.hour not in (6,10): continue
        a=[x for x in ks[:i] if x.hour==18 and k-x<timedelta(hours=17)]
        if not a: continue
        pc=candle(C[a[-1]])
    else:
        if ks[i]-ks[i-1]>timedelta(hours=8): continue
        pc=candle(C[ks[i-1]])
    bias=1 if pc[3]>pc[0] else -1; op=B[0][1]; trade=None
    for j in range(SB,len(B)):
        seg=B[:j]
        if bias>0:
            li=min(range(len(seg)),key=lambda z:seg[z][3]); lo=seg[li][3]
            if lo>=op or li<SB-1: continue
            sh=max(x[2] for x in seg[max(0,li-SB):li+1])
            if B[j][4]>sh and B[j][3]>lo: trade=(j,B[j][4],lo); break
        else:
            hi=max(range(len(seg)),key=lambda z:seg[z][2]); hv=seg[hi][2]
            if hv<=op or hi<SB-1: continue
            sl=min(x[3] for x in seg[max(0,hi-SB):hi+1])
            if B[j][4]<sl and B[j][2]<hv: trade=(j,B[j][4],hv); break
    if not trade: continue
    j,e,stop=trade; risk=abs(e-stop)
    if risk<0.5: continue
    tgt=e+bias*RT*risk; px=None; rest=B[j+1:]+C[ks[i+1]]
    for z in rest:
        if (z[3]<=stop) if bias>0 else (z[2]>=stop): px=stop; break
        if (z[2]>=tgt) if bias>0 else (z[3]<=tgt): px=tgt; break
        last=z[4]
    if px is None: px=rest[-1][4] if rest else e
    res.append((k,bias*(px-e)/risk,bias*(px-e)-0.5))
def rep(lab,xs):
    if len(xs)<3: return
    R=[x[1] for x in xs]; P=[x[2] for x in xs]; m=st.mean(R); se=st.pstdev(R)/math.sqrt(len(R))
    print(f'{F} {MODE} RT={RT} SB={SB} {lab:10s} n={len(R):4d} avgR {m:+.3f} CI[{m-1.96*se:+.3f},{m+1.96*se:+.3f}] win {100*sum(x>0 for x in R)/len(R):.0f}% pts {st.mean(P):+.2f}')
for y in sorted({x[0].year for x in res}): rep(str(y),[x for x in res if x[0].year==y])
for h in (18,22,2,6,10,14): rep(f'start {h:02d}',[x for x in res if x[0].hour==h])
