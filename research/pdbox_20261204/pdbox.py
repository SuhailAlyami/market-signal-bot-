"""TikTok 'previous-day box' (owner video 2026-12-04): box = prior session high/low (SPX RTH), mid = 50%.
Long: a 15m bar that trades at/below the box low (sweep: low <= L) and closes back inside (close >= L) with a long
lower wick (>= WICK of its range) = trap; entry = buy-stop at that bar's high within the next 4 bars (resting order,
causal); stop = the trap bar's low; target = box mid (TGT=mid) or box high (TGT=high); exit 15:55 at the latest.
Short = mirror at the box high. Entries 09:45-15:00, first trade per side per day."""
import gzip, csv, glob, os, sys, json, math, statistics as st
from datetime import datetime
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York'); S=sys.argv[1]; WICK=float(sys.argv[2]); TGT=sys.argv[3]; SRC=sys.argv[4]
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
days=load(); ds=sorted(days); res=[]
for p,d in zip(ds,ds[1:]):
    pm=days[p]; H=max(b[1] for b in pm.values()); L=min(b[2] for b in pm.values()); M=(H+L)/2; m=days[d]
    B=[]
    for s in range(570,960,15):
        g=[m[q] for q in range(s,s+15) if q in m]
        if g: B.append((s,g[0][0],max(y[1] for y in g),min(y[2] for y in g),g[-1][3]))
    for side in (1,-1):
        for j,(t,o,h,l,c) in enumerate(B):
            if not 570<=t<=885: continue
            rg=h-l
            if rg<=0: continue
            if side>0: trap= l<=L and c>=L and (min(o,c)-l)/rg>=WICK
            else: trap= h>=H and c<=H and (h-max(o,c))/rg>=WICK
            if not trap: continue
            e=h if side>0 else l; stop=l if side>0 else h; tgt=(M if TGT=='mid' else (H if side>0 else L))
            if (tgt-e)*side<=0: break
            k0=None
            for k in range(j+1,min(j+5,len(B))):
                if B[k][0]>900: break
                if (B[k][2]>=e) if side>0 else (B[k][3]<=e): k0=k; break
            if k0 is None: break
            px=None; risk=abs(e-stop)
            for k in range(k0,len(B)):
                b=B[k]
                if (b[3]<=stop) if side>0 else (b[2]>=stop): px=stop; break
                if k>k0 and ((b[2]>=tgt) if side>0 else (b[3]<=tgt)): px=tgt; break
                last=b[4]
            if px is None: px=last
            res.append((d,side*(px-e)/risk,side*(px-e)-0.5,abs(tgt-e)/risk))
            break
for y in sorted({r[0][:4] for r in res}):
    R=[r[1] for r in res if r[0][:4]==y]; P=[r[2] for r in res if r[0][:4]==y]
    m_=st.mean(R); se=st.pstdev(R)/math.sqrt(len(R)) if len(R)>1 else 0
    print(f'{SRC} WICK={WICK} TGT={TGT} {y} n={len(R)} avgR {m_:+.3f} CI[{m_-1.96*se:+.3f},{m_+1.96*se:+.3f}] win {100*sum(r>0 for r in R)/len(R):.0f}% pts {st.mean(P):+.2f} R:R {st.median(r[3] for r in res if r[0][:4]==y):.1f}')
