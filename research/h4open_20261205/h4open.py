"""TikTok '4H candle' (owner video 2026-12-05). SPX RTH 4H candles as TradingView: 09:30-13:30 and 13:30-16:00.
Bias = direction of the previous 4H candle. Inside the current 4H candle, on 15m: bullish bias -> price trades below
the 4H open (discount); after the lowest low so far (sweep), a 15m close above the highest high of the SB bars before
that low = structure break -> buy at that close; stop = the low; target = RT x risk; exit by 15:55. Bearish mirror.
One trade per 4H candle. Entries must be at least 15 min before 15:45."""
import gzip, csv, glob, os, sys, json, math, statistics as st
from datetime import datetime
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York'); S=sys.argv[1]; RT=float(sys.argv[2]); SB=int(sys.argv[3]); SRC=sys.argv[4]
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
        for d in sorted(SS):
            m={}
            for x in csv.DictReader(SS[d]['csv'].splitlines()):
                h,mm=x['time'].split(':'); m[int(h)*60+int(mm)]=(float(x['open']),float(x['high']),float(x['low']),float(x['close']))
            if len(m)>=200: out[d]=m
    return out
def agg(m,a,b,tf):
    B=[]
    for s in range(a,b,tf):
        g=[m[q] for q in range(s,min(s+tf,b)) if q in m]
        if g: B.append((s,g[0][0],max(y[1] for y in g),min(y[2] for y in g),g[-1][3]))
    return B
days=load(); ds=sorted(days); res=[]
for p,d in zip(ds,ds[1:]):
    m=days[d]; pm=days[p]
    prev2=agg(pm,810,960,150); 
    if not prev2: continue
    prev=prev2[0]
    for a,b in ((570,810),(810,960)):
        cur=agg(m,a,b,b-a)
        if not cur: continue
        bias=1 if prev[4]>prev[1] else -1; op=cur[0][1]
        B=agg(m,a,b,15); trade=None
        for j in range(SB,len(B)):
            if B[j][0]>b-30 or B[j][0]>915: break
            seg=B[:j]
            if bias>0:
                lows=[x[3] for x in seg]; li=min(range(len(seg)),key=lambda q:lows[q]); lo=lows[li]
                if lo>=op or li<SB-1: continue
                sh=max(x[2] for x in seg[max(0,li-SB):li+1])
                if B[j][4]>sh and B[j][3]>lo:
                    e=B[j][4]; stop=lo; trade=(j,e,stop); break
            else:
                highs=[x[2] for x in seg]; hi_=max(range(len(seg)),key=lambda q:highs[q]); hv=highs[hi_]
                if hv<=op or hi_<SB-1: continue
                sl=min(x[3] for x in seg[max(0,hi_-SB):hi_+1])
                if B[j][4]<sl and B[j][2]<hv:
                    e=B[j][4]; stop=hv; trade=(j,e,stop); break
        if trade:
            j,e,stop=trade; risk=abs(e-stop); tgt=e+bias*RT*risk; px=None
            for k in range(B[j][0]+15,956):
                z=m.get(k)
                if not z: continue
                if (z[2]<=stop) if bias>0 else (z[1]>=stop): px=stop; break
                if (z[1]>=tgt) if bias>0 else (z[2]<=tgt): px=tgt; break
                last=z[3]
            if px is None: px=last
            res.append((d,bias*(px-e)/risk,bias*(px-e)-0.5))
        prev=cur[0]
for y in sorted({r[0][:4] for r in res}):
    R=[r[1] for r in res if r[0][:4]==y]; P=[r[2] for r in res if r[0][:4]==y]
    m_=st.mean(R); se=st.pstdev(R)/math.sqrt(len(R))
    print(f'{SRC} RT={RT} SB={SB} {y} n={len(R)} avgR {m_:+.3f} CI[{m_-1.96*se:+.3f},{m_+1.96*se:+.3f}] win {100*sum(r>0 for r in R)/len(R):.0f}% pts {st.mean(P):+.2f}')
