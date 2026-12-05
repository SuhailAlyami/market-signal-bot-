"""ICT concept grid on SPX (owner request 2026-12-05). Reversal after a liquidity sweep, every combination of:
  context (what is swept): N5 / N10 (lowest low / highest high of previous 5/10 bars), PDHL (prior-day high/low),
                           OR30 (09:30-10:00 range)
  entry:   ENG  close of the first bar within 6 bars that closes beyond the previous bar's high (long) / low (short)
           BOS  close of the first bar within 6 bars that closes beyond the high/low of the 3 bars before the sweep extreme
           FVG  limit at the 50% of the first FVG (in the trade direction) formed within 6 bars, filled within 6 bars
           R50  limit at 50% of the sweep bar, within 6 bars
  timeframe 5m / 15m; window W1 10:00-11:30, W2 11:30-14:00, W3 14:00-15:00 (sweep bar start); target 1R / 2R / 3R;
  stop = the swept extreme (updated if price makes a new extreme before entry -> no trade); exit after 60 min.
First trade per day per variant. 0.5 pt cost. Train 2025, test 2026 (Dukascopy US500 1m), + Nov-Dec 2026 Yahoo."""
import gzip, csv, glob, os, sys, json, math, statistics as st, itertools, pickle
from datetime import datetime
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York'); S=sys.argv[1]
def load():
    out={}
    for f in sorted(glob.glob(S+'/duka/data/archive/dukascopy/spx_history/GSPC/*.csv.gz')):
        m={}
        for x in csv.DictReader(gzip.open(f,'rt')):
            t=datetime.fromisoformat(x['timestamp']).astimezone(NY); k=t.hour*60+t.minute
            if 570<=k<960: m[k]=(float(x['Open']),float(x['High']),float(x['Low']),float(x['Close']))
        if len(m)>=370: out[os.path.basename(f)[:10]]=m
    SS=json.load(open(S+'/sessions.json'))
    for d in sorted(k for k in SS if k>'2026-11-10'):
        m={}
        for x in csv.DictReader(SS[d]['csv'].splitlines()):
            h,mm=x['time'].split(':'); m[int(h)*60+int(mm)]=(float(x['open']),float(x['high']),float(x['low']),float(x['close']))
        if len(m)>=200: out[d]=m
    return out
def agg(m,tf):
    B=[]
    for s in range(570,960,tf):
        g=[m[q] for q in range(s,s+tf) if q in m]
        if g: B.append((s,g[0][0],max(y[1] for y in g),min(y[2] for y in g),g[-1][3]))
    return B
WIN={'W1':(600,690),'W2':(690,840),'W3':(840,900)}
CTX=['N5','N10','PDHL','OR30']; ENT=['ENG','BOS','FVG','R50']; TFS=[5,15]; RTS=[1,2,3]
days=load(); ds=sorted(days); res={}   # key -> list of (day, R, pts)
for p,d in zip(ds,ds[1:]):
    m=days[d]; pm=days[p]; PH=max(b[1] for b in pm.values()); PL=min(b[2] for b in pm.values())
    for tf in TFS:
        B=agg(m,tf); H=60//tf
        ORH=max(b[2] for b in B if b[0]<600); ORL=min(b[3] for b in B if b[0]<600)
        for ctx in CTX:
            # sweep events: (j, side, extreme) side=+1 long (swept a low)
            ev=[]
            for j in range(10,len(B)):
                t,o,h,l,c=B[j]
                if not 600<=t<900: continue
                if ctx in('N5','N10'):
                    n=5 if ctx=='N5' else 10; lo=min(b[3] for b in B[j-n:j]); hi=max(b[2] for b in B[j-n:j])
                elif ctx=='PDHL': lo,hi=PL,PH
                else: lo,hi=ORL,ORH
                if l<lo and c>lo: ev.append((j,1,l))
                if h>hi and c<hi: ev.append((j,-1,h))
            for win,(w0,w1) in WIN.items():
                evw=[e for e in ev if w0<=B[e[0]][0]<w1]
                for ent in ENT:
                    trade=None
                    for j,side,ext in evw:
                        e=None; k0=None; stop=ext
                        for k in range(j+1,min(j+7,len(B))):
                            o,h,l,c=B[k][1:]
                            if ent=='R50' and k>j:
                                lvl=(B[j][2]+B[j][3])/2
                                if (l<=lvl) if side>0 else (h>=lvl): e,k0=lvl,k; break   # fill first: a stop in this bar is a loss
                            if (l<stop) if side>0 else (h>stop): break      # new extreme before any fill: no trade
                            if ent=='ENG' and ((c>B[k-1][2]) if side>0 else (c<B[k-1][3])): e,k0=c,k+1; break
                            if ent=='BOS':
                                sw=B[max(0,j-3):j+1]
                                if (c>max(b[2] for b in sw)) if side>0 else (c<min(b[3] for b in sw)): e,k0=c,k+1; break
                            if ent=='FVG' and k>=j+2:
                                a,cc=B[k-2],B[k]
                                if side>0 and cc[3]>a[2]: lvl=(a[2]+cc[3])/2
                                elif side<0 and cc[2]<a[3]: lvl=(cc[2]+a[3])/2
                                else: continue
                                for q in range(k+1,min(k+7,len(B))):
                                    if (B[q][3]<=lvl) if side>0 else (B[q][2]>=lvl): e,k0=lvl,q; break
                                break
                        if e is None or abs(e-stop)<0.5 or (e-stop)*side<=0: continue
                        trade=(side,e,stop,k0); break
                    if not trade: continue
                    side,e,stop,k0=trade; risk=abs(e-stop); limit=ent in ('R50','FVG')
                    if limit:   # resolve fill and exit on 1-minute bars
                        t0=B[k0][0]; fm=None
                        for q in range(t0,t0+tf):
                            z=m.get(q)
                            if z and ((z[2]<=e) if side>0 else (z[1]>=e)): fm=q; break
                        if fm is None: continue
                        for rt in RTS:
                            tgt=e+side*rt*risk; px=None; last=e
                            for q in range(fm,min(fm+60,960)):
                                z=m.get(q)
                                if not z: continue
                                if (z[2]<=stop) if side>0 else (z[1]>=stop): px=stop; break
                                if q>fm and ((z[1]>=tgt) if side>0 else (z[2]<=tgt)): px=tgt; break
                                last=z[3]
                            if px is None: px=last
                            res.setdefault((ctx,ent,tf,win,rt),[]).append((d,side*(px-e)/risk,side*(px-e)-0.5))
                        continue
                    for rt in RTS:
                        tgt=e+side*rt*risk; px=None
                        for q in range(k0,min(k0+H,len(B))):
                            z=B[q]
                            if (z[3]<=stop) if side>0 else (z[2]>=stop): px=stop; break
                            if limit and q==k0: continue          # fill bar: stop counts, target does not (unknown order)
                            if (z[2]>=tgt) if side>0 else (z[3]<=tgt): px=tgt; break
                        if px is None: px=B[min(k0+H-1,len(B)-1)][4]
                        res.setdefault((ctx,ent,tf,win,rt),[]).append((d,side*(px-e)/risk,side*(px-e)-0.5))
pickle.dump(res,open(S+'/ict/res.pkl','wb')); print('variants',len(res))
