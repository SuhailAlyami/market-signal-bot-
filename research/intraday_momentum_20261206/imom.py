"""Intraday momentum (Gao, Han, Li, Zhou 2018, JFE): the first half-hour return (prior close -> 10:00) predicts the
last half-hour return (15:30 -> 16:00). Pre-registered single rule: at 15:30 go long if r1 > 0, short if r1 < 0,
exit at the 15:59 close; 0.5 pt cost. Variants reported, not chosen: all days / prior-day GEX rank < 1/2 (low GEX,
trend days) / |r1| above its trailing 60-day median. Dukascopy US500 1m RTH 2025 / 2026."""
import gzip,csv,glob,os,sys,statistics as st,math,bisect
from datetime import datetime
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York'); S=sys.argv[1]
D={}
for f in sorted(glob.glob(S+'/duka/data/archive/dukascopy/spx_history/GSPC/*.csv.gz')):
    m={}
    for x in csv.DictReader(gzip.open(f,'rt')):
        t=datetime.fromisoformat(x['timestamp']).astimezone(NY); m[t.hour*60+t.minute]=(float(x['Open']),float(x['Close']))
    if all(k in m for k in (570,599,929,959)): D[os.path.basename(f)[:10]]=m
G=[(r['date'],float(r['gex'])) for r in csv.DictReader(open(S+'/DIX.csv'))]; GD=[g[0] for g in G]
def grank(d):
    i=bisect.bisect_left(GD,d)-1
    if i<251: return None
    w=[g for _,g in G[i-251:i+1]]; return sum(x<w[-1] for x in w)/len(w)
ds=sorted(D); rows=[]
for p,d in zip(ds,ds[1:]):
    pc=D[p][959][1]; m=D[d]; r1=m[599][1]-pc; e=m[929][1]; x=m[959][1]
    if r1==0: continue
    sd=1 if r1>0 else -1; rows.append((d,abs(r1),grank(d),sd*(x-e)-0.5,x-e))
def rep(name,v):
    for yr in ('2025','2026'):
        z=[r[3] for r in v if r[0][:4]==yr]; mu=st.mean(z); se=st.stdev(z)/math.sqrt(len(z))
        print(f"{name:14s} {yr} n={len(z):3d} avg pts={mu:+.2f} t={mu/se:+.1f} win={100*sum(q>0 for q in z)/len(z):.0f}%")
rep('ALL',rows); rep('LOW GEX',[r for r in rows if r[2] is not None and r[2]<0.5])
big=[r for i,r in enumerate(rows) if i>=60 and r[1]>st.median(q[1] for q in rows[i-60:i])]   # trailing 60-day median
rep('BIG r1',big)
z=[r[4] for r in rows]; print('baseline last-30m drift (long always, no cost):',round(st.mean(z),2))
