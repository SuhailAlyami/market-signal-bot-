"""Previous daily candle zone (owner video 2026-12-06, sheirko): after a bullish day, the buy zone is between that
day's open and low; next day wait for price to sweep into the zone, then a break of structure up and an FVG, buy the
FVG, stop under the sweep low, target the previous day's high (bearish day: mirror, sell zone open-high, target low).
SPX RTH candles (Dukascopy US500 1m 2025 / 2026 + Yahoo Nov-Dec). Long only after a green day, short only after a
red day (same code on negated prices). Setups 09:35-15:00 NY, exit by 15:55, 0.5 pt cost, 1m exits.
  in-zone: a bar's low <= prior open (and the setup is void once a bar closes below the prior low)
  BOS   : after the in-zone bar, the first close above the highest high of the previous N bars (N = 6)
  entries: BOS = at that close; FVG = limit at 50% of the first bullish FVG whose 3rd bar is the BOS bar or within
           the next 2 bars, filled within 6 bars; stop = lowest low since the zone was entered
  targets: PH = prior-day high (needs >= 1R) or 2R. Timeframes 1m / 5m. BASE: buy at the prior open on the first touch,
  stop prior low, target prior high. Earliest trade per day per variant."""
import sys,os,statistics as st,math
S=sys.argv[1]; sys.argv=['x',S]
R0=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(R0,'liquidity_run_20261205','lrun.py')).read().split('days=load()')[0])
def ex(m,e,stop,tgt,t0,fmin=-1):
    last=e
    for q in range(t0,956):
        z=m.get(q)
        if not z: continue
        if z[2]<=stop: return stop
        if q!=fmin and z[1]>=tgt: return tgt
        last=z[3]
    return last
def setups(B,m,tf,PO,PL,PH):
    out=[]; k0=None
    for i,b in enumerate(B):
        if b[0]<575 or b[0]>900: continue
        if b[4]<PL: return out
        if b[3]<=PO: k0=i; break
    if k0 is None: return out
    fm=next((q for q in range(B[k0][0],B[k0][0]+tf) if q in m and m[q][2]<=PO),None)
    if fm is not None: out.append(('BASE',PO,PL,PH,fm,fm))
    low=B[k0][3]
    for k in range(k0+1,len(B)):
        if B[k][4]<PL or B[k][0]>900: break
        if k>=6 and B[k][4]>max(b[2] for b in B[k-6:k]):
            out.append(('BOS',B[k][4],low,PH,B[k][0]+tf,-1))
            for q in range(k,min(k+3,len(B))):
                x,y=B[q-2],B[q]
                if y[3]>x[2] and x[2]>low:
                    e=(x[2]+y[3])/2
                    f=next((r for r in range(y[0]+tf,min(y[0]+7*tf,956)) if r in m and m[r][2]<=e),None)
                    if f: out.append(('FVG',e,low,PH,f,f))
                    break
            break
        low=min(low,B[k][3])
    return out
days=load(); ds=sorted(days); res={}
for p,d in zip(ds,ds[1:]):
    pm=days[p]; ks=sorted(pm); PO=pm[ks[0]][0]; PC=pm[ks[-1]][3]
    PH=max(z[1] for z in pm.values()); PL=min(z[2] for z in pm.values())
    sd=1 if PC>PO else -1
    m={k:((v[0],v[1],v[2],v[3]) if sd>0 else (-v[0],-v[2],-v[1],-v[3])) for k,v in days[d].items()}
    po,pl,ph=(PO,PL,PH) if sd>0 else (-PO,-PH,-PL)
    best={}
    for tf in (1,5):
        for ent,e,stop,T,t0,fmin in setups(agg(m,tf),m,tf,po,pl,ph):
            r=e-stop
            if r<0.5: continue
            for tg in ('PH','2R'):
                if ent=='BASE' and (tg!='PH' or tf!=1): continue
                tgt=T if tg=='PH' else e+2*r
                if tg=='PH' and T-e<r and ent!='BASE': continue
                key=(tf,ent,tg)
                if key in best: continue
                px=ex(m,e,stop,tgt,t0,fmin); best[key]=(d,(px-e-0.5)/r,px-e-0.5)
    for k,v in best.items(): res.setdefault(k,[]).append(v)
def stat(x):
    if len(x)<5: return (len(x),None,None,f"n={len(x):3d}")
    mu=st.mean(x); se=st.stdev(x)/math.sqrt(len(x)); return (len(x),mu,mu/se,f"n={len(x):3d} R={mu:+.3f} t={mu/se:+.1f}")
rows=[]
for k,v in sorted(res.items()):
    a=[r for d,r,_ in v if d<'2026']; b=[r for d,r,_ in v if '2026'<=d<'2026-11-11']; c=[r for d,r,_ in v if d>='2026-11-11']
    pa=st.mean([q for d,_,q in v if d<'2026']); pb=st.mean([q for d,_,q in v if '2026'<=d<'2026-11-11'])
    sa,sb,sc=stat(a),stat(b),stat(c); rows.append((k,sa,sb))
    print(f"{k[0]}m {k[1]:4s} {k[2]} | 2025 {sa[3]:24s} pts={pa:+.2f} | 2026 {sb[3]:24s} pts={pb:+.2f} | Nov-Dec {sc[3]}")
best=max((r for r in rows if r[1][2] is not None and r[1][0]>=30 and r[0][1]!='BASE'),key=lambda r:r[1][2])
print('\nchosen on 2025:',best[0],best[1][3],'-> 2026',best[2][3])
print('positive both years:',sum(1 for r in rows if r[1][1] and r[2][1] and r[1][1]>0 and r[2][1]>0),'of',len(rows))
