"""TikTok IFVG setup (owner video 2026-12-05). Bullish FVG (low[i] > high[i-2]) whose 3rd bar closes INSIDE the 2nd
bar's body (close[i] <= max(open,close)[i-1]) = weak gap. If within W bars a bar closes below the gap bottom, the gap
is inverted (IFVG = resistance). Then a bar trades back up into the IFVG (high >= gap bottom) and closes bearish below
the gap bottom = rejection -> short at that close; stop = gap top; target = the lowest low of the 6 bars before the gap
('previous low'). Exit at stop/target/60 min. Mirror for bearish gaps. Signals 10:00-15:00. Non-overlapping trades."""
import gzip, csv, glob, os, sys, json, math, statistics as st
from datetime import datetime
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York'); S=sys.argv[1]; TF=int(sys.argv[2]); W=int(sys.argv[3]); SRC=sys.argv[4]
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
    i=8
    while i<len(B)-2:
        if not 600<=B[i][0]<=900: i+=1; continue
        a,b,c=B[i-2],B[i-1],B[i]; done=None
        for gs in (1,-1):   # gs = gap direction; trade is the opposite
            if gs>0 and c[3]>a[2] and c[4]<=max(b[1],b[4]): bot,top=a[2],c[3]
            elif gs<0 and c[2]<a[3] and c[4]>=min(b[1],b[4]): bot,top=c[2],a[3]
            else: continue
            side=-gs; inv=None
            for k in range(i+1,min(i+1+W,len(B))):
                if (B[k][4]<bot) if gs>0 else (B[k][4]>top): inv=k; break
            if inv is None: continue
            prev=B[max(0,i-8):i-2]
            tgt=min(x[3] for x in prev) if side<0 else max(x[2] for x in prev)
            for k in range(inv+1,min(inv+1+W,len(B))):
                o,h,l,cl=B[k][1:]
                if (cl>top) if gs>0 else (cl<bot): break
                if (h>=bot and cl<o and cl<bot) if gs>0 else (l<=top and cl>o and cl>top):
                    stop=top if gs>0 else bot
                    if (tgt-cl)*side<=0.5 or abs(cl-stop)<=0.5: break
                    px=None
                    for q in range(k+1,min(k+1+H,len(B))):
                        z=B[q]
                        if (z[2]>=stop) if side<0 else (z[3]<=stop): px=stop; break
                        if (z[3]<=tgt) if side<0 else (z[2]>=tgt): px=tgt; break
                    if px is None: px=B[min(k+H,len(B)-1)][4]
                    res.append((d,side*(px-cl)/abs(cl-stop),side*(px-cl)-0.5)); done=k+H; break
            if done: break
        i=(done if done else i)+1
for y in sorted({r[0][:4] for r in res}):
    R=[r[1] for r in res if r[0][:4]==y]; P=[r[2] for r in res if r[0][:4]==y]
    m_=st.mean(R); se=st.pstdev(R)/math.sqrt(len(R)) if len(R)>1 else 0
    print(f'{SRC} TF={TF} W={W} {y} n={len(R)} avgR {m_:+.3f} CI[{m_-1.96*se:+.3f},{m_+1.96*se:+.3f}] win {100*sum(r>0 for r in R)/len(R):.0f}% pts {st.mean(P):+.2f}')
