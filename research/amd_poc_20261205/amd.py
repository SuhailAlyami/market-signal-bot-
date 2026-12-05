"""AMD + POC retest (owner video 2026-12-05, traders.note): accumulation range -> manipulation sweep of one side ->
breakout through the other side -> first retest of the range's POC from the breakout side with a reaction -> entry.
SPX proxy: Dukascopy US500 CFD 1m RTH 2025-01..2026-11-10 (CFD volume; not exchange volume). Signal bars 5m.
  range    : N consecutive 5m bars (N=12 or 24) starting 09:30-13:30 whose width <= K x mean bar range (K=3 or 4)
  POC      : VOL = price bin (0.5 pt) with most 1m volume inside the range; TPO = bin with most 1m bars
  long     : within 12 bars after the range a low below the range low (sweep), then a close above the range high
             (cancelled if a bar closes back below the sweep bar's low first), then within 12 bars the first bar whose low touches the POC:
             RC  = enter at the first close above that bar's... enter at the touch bar's close if it closes above the POC,
                   stop = the touch bar's low; LIM = limit at POC (filled by the touch), stop = sweep low
  short mirror. Targets 2R / 3R, exit 15:55 or 90 min, 0.5 pt cost, stop/target on 1m bars, fill minute: stop only.
First (earliest entry) trade per day per variant. Choose on 2025, judge on 2026."""
import gzip,csv,glob,os,sys,statistics as st,math
from datetime import datetime
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York'); S=sys.argv[1]
days={}
for f in sorted(glob.glob(S+'/duka/data/archive/dukascopy/spx_history/GSPC/*.csv.gz')):
    m={}
    for x in csv.DictReader(gzip.open(f,'rt')):
        t=datetime.fromisoformat(x['timestamp']).astimezone(NY); k=t.hour*60+t.minute
        if 570<=k<960: m[k]=(float(x['Open']),float(x['High']),float(x['Low']),float(x['Close']),float(x['Volume'] or 0))
    if len(m)>=370: days[os.path.basename(f)[:10]]=m
def agg(m,tf=5):
    B=[]
    for s in range(570,960,tf):
        g=[m[q] for q in range(s,s+tf) if q in m]
        if g: B.append((s,g[0][0],max(y[1] for y in g),min(y[2] for y in g),g[-1][3]))
    return B
def poc(m,t0,t1,mode):
    H={}
    for q in range(t0,t1):
        z=m.get(q)
        if not z: continue
        lo=int(z[2]*2); hi=int(z[1]*2)
        w=(z[4] if mode=='VOL' else 1)/(hi-lo+1)
        for b in range(lo,hi+1): H[b]=H.get(b,0)+w
    return (max(H,key=H.get)+0.5)/2 if H else None
def ex(m,side,e,stop,tgt,t0,fill_min):
    last=e
    for q in range(t0,min(t0+90,956)):
        z=m.get(q)
        if not z: continue
        if (z[2]<=stop) if side>0 else (z[1]>=stop): return stop
        if q!=fill_min and ((z[1]>=tgt) if side>0 else (z[2]<=tgt)): return tgt
        last=z[3]
    return last
res={}
for d,m in days.items():
    B=agg(m); done={}
    for N in (12,24):
        for K in (3,4):
            for i in range(0,len(B)-N):
                if B[i][0]>810: break
                R=B[i:i+N]; hi=max(b[2] for b in R); lo=min(b[3] for b in R)
                if hi-lo>K*st.mean(b[2]-b[3] for b in R): continue
                j0=i+N
                for mode in ('VOL','TPO'):
                    P=poc(m,R[0][0],R[-1][0]+5,mode)
                    for side in (1,-1):
                        sw=None; bo=None
                        for k in range(j0,min(j0+12,len(B))):
                            if (B[k][3]<lo) if side>0 else (B[k][2]>hi): sw=k; break
                        if sw is None: continue
                        ext=ext0=B[sw][3] if side>0 else B[sw][2]
                        for k in range(sw,min(sw+24,len(B))):
                            if k>sw and ((B[k][4]<ext0) if side>0 else (B[k][4]>ext0)): break   # closed back beyond the sweep: invalid
                            ext=min(ext,B[k][3]) if side>0 else max(ext,B[k][2])
                            if (B[k][4]>hi) if side>0 else (B[k][4]<lo): bo=k; break
                        if bo is None: continue
                        for k in range(bo+1,min(bo+13,len(B))):
                            t,o,h,l,c=B[k]
                            if not ((l<=P) if side>0 else (h>=P)): continue
                            cand=[]
                            fm=next((q for q in range(t,t+5) if q in m and ((m[q][2]<=P) if side>0 else (m[q][1]>=P))),None)
                            if fm is not None: cand.append(('LIM',P,ext,fm,fm))
                            if (c>P) if side>0 else (c<P): cand.append(('RC',c,l if side>0 else h,t+5,-1))
                            for ent,e,stop,t0,fmin in cand:
                                if (e-stop)*side<0.5: continue
                                for rt in (2,3):
                                    key=(N,K,mode,ent,rt)
                                    if key in done and done[key][0]<=t0: continue      # keep the earliest entry of the day
                                    px=ex(m,side,e,stop,e+side*rt*abs(e-stop),t0,fmin)
                                    done[key]=(t0,(d,(side*(px-e)-0.5)/abs(e-stop),side*(px-e)-0.5))
                            break
    for key,(t0,r) in done.items(): res.setdefault(key,[]).append(r)
def stat(x):
    if len(x)<5: return (len(x),None,None,f"n={len(x):3d}")
    mu=st.mean(x); se=st.stdev(x)/math.sqrt(len(x)); return (len(x),mu,mu/se,f"n={len(x):3d} R={mu:+.3f} t={mu/se:+.1f}")
rows=[]
for k,v in sorted(res.items()):
    a=[r for d,r,_ in v if d<'2026']; b=[r for d,r,_ in v if d>='2026']
    pa=st.mean([p for d,_,p in v if d<'2026'] or [0]); pb=st.mean([p for d,_,p in v if d>='2026'] or [0])
    sa,sb=stat(a),stat(b); rows.append((k,sa,sb))
    print(f"N{k[0]} K{k[1]} {k[2]} {k[3]:3s} {k[4]}R | 2025 {sa[3]:24s} pts={pa:+.2f} | 2026 {sb[3]:24s} pts={pb:+.2f}")
best=max((r for r in rows if r[1][2] is not None and r[1][0]>=30),key=lambda r:r[1][2])
print('\nchosen on 2025:',best[0],best[1][3],'-> 2026',best[2][3])
print('positive both years:',sum(1 for r in rows if r[1][1] and r[2][1] and r[1][1]>0 and r[2][1]>0),'of',len(rows))
