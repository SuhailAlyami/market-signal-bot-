"""Inducement (IDM) trap (owner video 2026-12-05). Long version (short = same on negated prices):
  1 impulse leaves a bullish FVG (bars a,b,c): zone = [a.low, c.low]  (order block + gap)
  2 price makes a high H1, pulls back (lowest low of the pullback = IDM, above the zone), then closes above H1 (BoS);
    T = highest high after the BoS (the "old high" target)
  3 price later trades below IDM (stops taken) and reaches the zone (low <= zone top) without closing below a.low
  4 after the touch: L = lowest low; CHoCH = close above the highest high of the previous 3 bars
  entries: CH  = CHoCH bar close, stop L;  GAP = limit at 50% of the first bullish FVG whose 3rd bar is the CHoCH bar
           or one of the next 2 bars, filled within 6 bars, stop L
  targets: OH = T (needs >= 1R) or 2R. 5m / 15m, setups 10:00-15:00 NY, exit by 15:55, 0.5 pt cost, exits on 1m bars,
  fill minute counts the stop only. First (earliest) trade per day per variant. Dukascopy US500 1m 2025 (train) /
  2026 (test) + Yahoo ^GSPC Nov-Dec 2026."""
import sys,os,statistics as st,math
S=sys.argv[1]; sys.argv=['x',S]
R0=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(R0,'liquidity_run_20261205','lrun.py')).read().split('days=load()')[0])
def ex(m,e,stop,tgt,t0,fmin):
    last=e
    for q in range(t0,956):
        z=m.get(q)
        if not z: continue
        if z[2]<=stop: return stop
        if q!=fmin and z[1]>=tgt: return tgt
        last=z[3]
    return last
def setups(B,m,tf):
    out=[]
    for i in range(2,len(B)):
        a,c=B[i-2],B[i]
        if not (c[3]>a[2]) or not 600<=c[0]<=900: continue
        zb,zt=a[3],c[3]
        k=i+1
        while k<len(B) and B[k][2]>=B[k-1][2]: k+=1        # end of the impulse
        if k>=len(B)-3: continue
        H1=max(b[2] for b in B[i:k]); idm=None; bos=None
        for q in range(k,min(k+12,len(B))):
            if B[q][4]<zb: break
            if B[q][4]>H1: bos=q; break
            idm=B[q][3] if idm is None else min(idm,B[q][3])
        if bos is None or idm is None or idm<=zt: continue
        T=B[bos][2]; sw=None
        for q in range(bos+1,min(bos+25,len(B))):
            if B[q][3]<idm: sw=q; break
            T=max(T,B[q][2])
        if sw is None: continue
        tch=None
        for q in range(sw,min(sw+13,len(B))):
            if B[q][4]<zb: break
            if B[q][3]<=zt: tch=q; break
        if tch is None: continue
        L=B[tch][3]; ch=None
        for q in range(tch+1,min(tch+13,len(B))):
            if B[q][4]<zb: break
            if B[q][4]>max(b[2] for b in B[q-3:q]): ch=q; break
            L=min(L,B[q][3])
        if ch is None: continue
        L=min(L,B[ch][3])
        out.append(('CH',B[ch][4],L,T,B[ch][0]+tf,-1,tf))
        for q in range(ch,min(ch+3,len(B))):
            x,y=B[q-2],B[q]
            if y[3]>x[2] and x[2]>L:
                e=(x[2]+y[3])/2; fm=None
                for r in range(y[0]+tf,min(y[0]+tf+6*tf,956)):
                    if r in m and m[r][2]<=e: fm=r; break
                if fm: out.append(('GAP',e,L,T,fm,fm,tf))
                break
    return out
days=load(); res={}
for d,m0 in days.items():
    best={}
    for sd in (1,-1):
        m={k:((v[0],v[1],v[2],v[3]) if sd>0 else (-v[0],-v[2],-v[1],-v[3])) for k,v in m0.items()}
        for tf in (5,15):
            for ent,e,L,T,t0,fm,_ in setups(agg(m,tf),m,tf):
                r=e-L
                if r<0.5: continue
                for tg in ('OH','2R'):
                    tgt=T if tg=='OH' else e+2*r
                    if tg=='OH' and T-e<r: continue
                    key=(tf,ent,tg)
                    if key in best and best[key][0]<=t0: continue
                    px=ex(m,e,L,tgt,t0,fm); best[key]=(t0,(px-e-0.5)/r,px-e-0.5)
    for k,(t0,R,p) in best.items(): res.setdefault(k,[]).append((d,R,p))
def stat(x):
    if len(x)<5: return (len(x),None,None,f"n={len(x):3d}")
    mu=st.mean(x); se=st.stdev(x)/math.sqrt(len(x)); return (len(x),mu,mu/se,f"n={len(x):3d} R={mu:+.3f} t={mu/se:+.1f}")
rows=[]
for k,v in sorted(res.items()):
    a=[r for d,r,_ in v if d<'2026']; b=[r for d,r,_ in v if '2026'<=d<'2026-11-11']; c=[r for d,r,_ in v if d>='2026-11-11']
    pa=st.mean([p for d,_,p in v if d<'2026'] or [0]); pb=st.mean([p for d,_,p in v if '2026'<=d<'2026-11-11'] or [0])
    sa,sb,sc=stat(a),stat(b),stat(c); rows.append((k,sa,sb))
    print(f"{k[0]:2d}m {k[1]:3s} {k[2]} | 2025 {sa[3]:24s} pts={pa:+.2f} | 2026 {sb[3]:24s} pts={pb:+.2f} | Nov-Dec {sc[3]}")
best=max((r for r in rows if r[1][2] is not None and r[1][0]>=30),key=lambda r:r[1][2])
print('\nchosen on 2025:',best[0],best[1][3],'-> 2026',best[2][3])
print('positive both years:',sum(1 for r in rows if r[1][1] and r[2][1] and r[1][1]>0 and r[2][1]>0),'of',len(rows))
