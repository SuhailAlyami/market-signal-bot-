"""Price the explosion detectors as 0DTE ATM option buys (backlog item, 2026-12-06).
Model (Bachelier, no IV change): remaining 1-sd move in points s(t) = Kc * S * VIX1D_open / 100 / 0.798 * sqrt(rem/330)
with rem = minutes to 16:00 and Kc = 0.037 (real SPXW calibration 2026-12-03/04: straddle = K*S*VIX1D/100 at 10:30,
K 0.035-0.038). Call value V = (S-X)N(z) + s n(z), z = (S-X)/s (put mirror). Buy the ATM option (X = S) at the signal
bar close in the signal direction; exits: H30 = value 30 min later, EOD = value at 15:55; 0.3 pt paid on each side
(spread). P&L in points per 1x SPX option and as % of premium. Baseline RND: same bars, random direction (seeded).
Limitations: VIX1D open as the day's IV, no intraday IV change (IV usually rises in explosions, so gains are likely
understated, and falls on quiet afternoons), modelled not traded prices."""
import sys,os,csv,bisect,statistics as st,math,json,random
from datetime import datetime,timezone
S=sys.argv[1]; sys.argv=['x',S]
R0=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(R0,'liquidity_run_20261205','lrun.py')).read().split('days=load()')[0])
from zoneinfo import ZoneInfo
r=json.load(open(os.path.join(S,'VIX1D.json')))['chart']['result'][0]; q=r['indicators']['quote'][0]
V1D={datetime.fromtimestamp(t,timezone.utc).astimezone(ZoneInfo('America/New_York')).date().isoformat():o
     for t,o in zip(r['timestamp'],q['open']) if o}
G=sorted((x['date'],float(x['gex'])) for x in csv.DictReader(open(os.path.join(S,'DIX.csv')))); GD=[g[0] for g in G]
def grank(d):
    i=bisect.bisect_left(GD,d)-1
    if i<251: return None
    w=[g for _,g in G[i-251:i+1]]; return sum(x<w[-1] for x in w)/len(w)
KC=0.037; COST=0.3
def N(z): return 0.5*(1+math.erf(z/math.sqrt(2)))
def n(z): return math.exp(-z*z/2)/math.sqrt(2*math.pi)
def val(Sp,X,s,d):
    if s<=1e-9: return max(0.0,d*(Sp-X))
    z=d*(Sp-X)/s; return d*(Sp-X)*N(z)+s*n(z)
def sig(S0,v,t): return KC*S0*v/100/0.798*math.sqrt(max(960-t,0)/330)
days=load(); out={}; rnd=random.Random(7)
for d in sorted(days):
    if d not in V1D: continue
    m=days[d]; B=agg(m,5); rk=grank(d); yr=d[:4] if d<'2026-11-11' else 'NovDec'; v=V1D[d]
    for i in range(12,len(B)):
        t,o,h,l,c=B[i]
        if not 600<=t<=900: continue
        hi=max(b[2] for b in B[i-12:i]); lo=min(b[3] for b in B[i-12:i])
        dd=1 if c>hi else -1 if c<lo else 0
        if not dd: continue
        names=['BRK']
        if (h-l)>=2*st.mean(b[2]-b[3] for b in B[i-12:i]):
            names.append('EXP')
            if rk is not None and rk<0.5: names.append('EXPL')
        t0=t+5; p0=val(c,c,sig(c,v,t0),dd)+COST
        for ex,t1 in (('H30',min(t0+30,955)),('EOD',955)):
            z=m.get(t1-1) or m.get(t1-2)
            if not z: continue
            S1=z[3]
            for nm in names:
                p1=val(S1,c,sig(c,v,t1),dd)-COST
                out.setdefault((nm,ex,yr),[]).append((p1-p0,(p1-p0)/p0))
            if 'EXP' in names:
                rd=rnd.choice((1,-1)); q0=val(c,c,sig(c,v,t0),rd)+COST; q1=val(S1,c,sig(c,v,t1),rd)-COST
                out.setdefault(('RND@EXP',ex,yr),[]).append((q1-q0,(q1-q0)/q0))
for nm in ('BRK','EXP','EXPL','RND@EXP'):
    for ex in ('H30','EOD'):
        line=f"{nm:8s} {ex}"
        for yr in ('2025','2026','NovDec'):
            x=out.get((nm,ex,yr),[])
            if len(x)<5: line+=f" | {yr} n={len(x)}"; continue
            pts=[a for a,_ in x]; pc=[b for _,b in x]; mu=st.mean(pts); se=st.stdev(pts)/math.sqrt(len(pts))
            line+=f" | {yr} n={len(x):4d} pts={mu:+.2f} t={mu/se:+.1f} ret={100*st.mean(pc):+.0f}% win={100*sum(a>0 for a in pts)/len(pts):.0f}%"
        print(line)
