"""TikTok FVG 50% (owner video 2026-12-05). Bullish FVG on bars (i-2,i-1,i): low[i] > high[i-2]. 'Regular' FVG when
bar i closes inside bar i-1's upper wick (close[i] <= high[i-1]); breakaway when it closes above (skipped, as the video).
Entry: within W bars a bar trades down to the FVG 50% and closes bullish (rejection) without closing below the gap
-> enter at that close. Stop = gap bottom (high[i-2]); target = the top (max high since bar i-1). Mirror for bearish.
Exit at stop/target/60 min/15:55. Signals 10:00-15:00. First trade per day (FIRST=1) or all non-overlapping."""
import gzip, csv, glob, os, sys, json, math, statistics as st
from datetime import datetime
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York'); S=sys.argv[1]; TF=int(sys.argv[2]); W=int(sys.argv[3]); SRC=sys.argv[4]; FIRST=sys.argv[5]=='1'
H=max(1,60//TF)
def load():
    out={}
    if SRC=='duka':
        for f in sorted(glob.glob(S+'/duka/data/archive/dukascopy/spx_history/GSPC/*.csv.gz')):
            m={}
            for x in csv.DictReader(gzip.open(f,'rt')):
                t=datetime.fromisoformat(x['timestamp']).astimezone(NY); k=t.hour*60+t.minute
                if 570<=k<960: m[k]=(float(x['Open']),float(x['High']),float(x['Low']),float(x['Close']))
            if len(m)>=370: out[os.path.basename(f)[:10]]=m
    else:
        SS=json.load(open(S+'/sessions.json'))
        for d in sorted(k for k in SS if k>'2026-11-10'):
            m={}
            for x in csv.DictReader(SS[d]['csv'].splitlines()):
                h,mm=x['time'].split(':'); m[int(h)*60+int(mm)]=(float(x['open']),float(x['high']),float(x['low']),float(x['close']))
            if len(m)>=200: out[d]=m
    return out
res=[]
for d,m in load().items():
    B=[]
    for s in range(570,960,TF):
        g=[m[q] for q in range(s,s+TF) if q in m]
        if g: B.append((s,g[0][0],max(y[1] for y in g),min(y[2] for y in g),g[-1][3]))
    i=2
    while i<len(B)-1:
        t=B[i][0]
        if not 600<=t<=900: i+=1; continue
        a,b,c=B[i-2],B[i-1],B[i]; trade=None
        for side in (1,-1):
            if side>0 and c[3]>a[2] and c[4]<=b[2]: bot,top=a[2],c[3]
            elif side<0 and c[2]<a[3] and c[4]>=b[3]: bot,top=c[2],a[3]
            else: continue
            mid=(bot+top)/2; ext=max(b[2],c[2]) if side>0 else min(b[3],c[3])
            for k in range(i+1,min(i+1+W,len(B))):
                o,h,l,cl=B[k][1:]
                if side>0: ext=max(ext,h)
                else: ext=min(ext,l)
                if (cl<bot) if side>0 else (cl>top): break
                if (l<=mid and cl>o) if side>0 else (h>=mid and cl<o):
                    e=cl; stop=bot if side>0 else top; tgt=ext
                    if (tgt-e)*side<=0.5 or (e-stop)*side<=0.5: break
                    px=None
                    for q in range(k+1,min(k+1+H,len(B))):
                        bb=B[q]
                        if (bb[3]<=stop) if side>0 else (bb[2]>=stop): px=stop; break
                        if (bb[2]>=tgt) if side>0 else (bb[3]<=tgt): px=tgt; break
                        last=bb[4]; qq=q
                    if px is None: px=B[min(k+H,len(B)-1)][4]
                    trade=(d,side*(px-e)/abs(e-stop),side*(px-e)-0.5,k+H); break
            if trade: break
        if trade:
            res.append(trade)
            if FIRST: break
            i=trade[3]
        i+=1
for y in sorted({r[0][:4] for r in res}):
    R=[r[1] for r in res if r[0][:4]==y]; P=[r[2] for r in res if r[0][:4]==y]
    m_=st.mean(R); se=st.pstdev(R)/math.sqrt(len(R))
    print(f'{SRC} TF={TF} W={W} first={FIRST} {y} n={len(R)} avgR {m_:+.3f} CI[{m_-1.96*se:+.3f},{m_+1.96*se:+.3f}] win {100*sum(r>0 for r in R)/len(R):.0f}% pts {st.mean(P):+.2f}')
