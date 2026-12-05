"""Frozen shadow rules (ENGULF, FVG50, LRUN) x prior-day GEX filter, owner request 2026-12-05.
GEX filter = rank of the previous trading day's GEX within its trailing 252 days (causal, no look-ahead):
LOW (<1/3), BELOWMED (<1/2), HIGH (>2/3, control), NONE. Rules exactly as frozen in research/forward_shadow/rules.py.
Choose on 2025 only (best t of avg R after 0.5 pt cost), then test that one choice on 2026 (Dukascopy to 11-10)
+ Yahoo Nov-Dec. ASIA4H (added on owner request): run on Dukascopy US500 CFD 15m bid, 24h, 2024-12..2026-12-05
(research/data_us500_24h, fetched by a one-off GitHub Actions run), a proxy for ES=F; weekend/holiday flat bars dropped."""
import sys,os,csv,bisect,statistics as st,math
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))          # research/
S=sys.argv[1]; sys.argv=['x',S]; sys.path.insert(0,os.path.join(R,'forward_shadow'))
exec(open(os.path.join(R,'liquidity_run_20261205','lrun.py')).read().split('days=load()')[0])   # load() / agg()
import rules
G=[(r['date'],float(r['gex'])) for r in csv.DictReader(open(os.path.join(S,'DIX.csv')))]; GD=[g[0] for g in G]
def rank(d):                      # rank of the last GEX strictly before day d within the 252 values before it
    i=bisect.bisect_left(GD,d)-1
    if i<252: return None
    w=[g for _,g in G[i-251:i+1]]; return sum(x<w[-1] for x in w)/len(w)
F={'NONE':lambda r:True,'LOW':lambda r:r<1/3,'BELOWMED':lambda r:r<0.5,'HIGH':lambda r:r>2/3}
days=load(); ds=sorted(days); T={'ENGULF':[],'FVG50':[],'LRUN':[]}
for p,d in zip(ds,ds[1:]):
    rk=rank(d)
    if rk is None: continue
    for t in rules.engulf(d,days[d]): T['ENGULF'].append((d,rk,t))
    for t in rules.fvg50(d,days[d]): T['FVG50'].append((d,rk,t))
    for t in rules.lrun(d,days[d],days[p]): T['LRUN'].append((d,rk,t))
import gzip
from datetime import datetime, timezone
bars=[]
for x in csv.DictReader(gzip.open(os.path.join(os.path.dirname(R),'research','data_us500_24h','us500_m15_bid.csv.gz'),'rt')):
    o,h,l,c=(float(x[k]) for k in ('open','high','low','close'))
    if o==h==l==c: continue                                   # flat filler (market closed)
    bars.append((datetime.fromtimestamp(int(x['timestamp'])/1000,timezone.utc).astimezone(NY),o,h,l,c))
for t in rules.asia4h(bars):
    rk=rank(t['day'])
    if rk is not None and t['day']<='2026-12-04': T.setdefault('ASIA4H',[]).append((t['day'],rk,t))
T['ALL3']=sorted(T['ENGULF']+T['FVG50']+T['LRUN'],key=lambda x:x[0])
T['ALL4']=sorted(T['ALL3']+T['ASIA4H'],key=lambda x:x[0])
def Rc(t): return t['points']/abs(t['entry']-t['stop'])        # R after cost
def stat(x):
    if len(x)<5: return (len(x),None,None,f"n={len(x):3d}")
    m=st.mean(x); se=st.stdev(x)/math.sqrt(len(x)); return (len(x),m,m/se,f"n={len(x):3d} R={m:+.3f} t={m/se:+.1f} lo95={m-1.96*se:+.2f}")
rows=[]
for rn,tr in T.items():
    for fn,f in F.items():
        a=[Rc(t) for d,r,t in tr if d<'2026' and f(r)]; b=[Rc(t) for d,r,t in tr if '2026'<=d<'2026-11-11' and f(r)]
        c=[Rc(t) for d,r,t in tr if d>='2026-11-11' and f(r)]
        sa,sb,sc=stat(a),stat(b),stat(c); rows.append((rn,fn,sa,sb,sc))
        print(f"{rn:6s} {fn:8s} | 2025 {sa[3]:36s} | 2026 {sb[3]:36s} | Nov-Dec {sc[3]}")
best=max((r for r in rows if r[2][2] is not None and r[2][0]>=20),key=lambda r:r[2][2])
print(f"\nchosen on 2025 (best t, n>=20): {best[0]} {best[1]}  2025 {best[2][3]}  ->  2026 {best[3][3]} | Nov-Dec {best[4][3]}")
