"""Three FVG types (owner video 2026-12-05, qimatrade): bullish FVG a,b,c (c.low > a.high), classified by c's close:
  T1 inside b's upper wick (b.close < c.close <= b.high)  -> claim: returns to the gap 50% then continues up
  T2 far above b's high (c.close > b.high + 0.5*range(b))  -> claim: breakaway gap, continues without return
  T2s just above b's high (between)                         -> (not in the video, kept for completeness)
  T3 inside b's body (c.close <= b.close)                  -> claim: gap gets filled and reverses down (IFVG)
Bearish mirror. SPX (Dukascopy US500 1m RTH 2025-01..2026-11-10 + Yahoo ^GSPC to 12-04), 5m and 15m, FVG completed
10:00-15:00 NY. Measured per type, over the next 60 min: P(touch gap 50%), P(fill whole gap = trade through a.high),
average signed move from c's close (points, + = in the FVG direction). Then the video's trades:
  T2 buy at c close, stop = gap bottom (a.high), 1R/2R, 60 min; T1 = existing frozen FVG50 rule (not re-tested);
  T3 IFVG: sell when a later bar closes below the gap bottom within 6 bars, stop = c high... = gap top, 1R/2R.
Costs 0.5 pt; exits on 1m bars, stop first."""
import sys,statistics as st,math
S=sys.argv[1]; sys.argv=['x',S]
exec(open(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))),'liquidity_run_20261205','lrun.py')).read().split('days=load()')[0])
def ex(m,side,e,stop,tgt,t0):
    last=e
    for q in range(t0,min(t0+60,960)):
        z=m.get(q)
        if not z: continue
        if (z[2]<=stop) if side>0 else (z[1]>=stop): return stop
        if (z[1]>=tgt) if side>0 else (z[2]<=tgt): return tgt
        last=z[3]
    return last
days=load(); D={}; TR={}
for d,m in days.items():
    yr='2025' if d<'2026' else '2026'
    for tf in (5,15):
        B=agg(m,tf); n=60//tf
        for i in range(2,len(B)):
            a,b,c=B[i-2],B[i-1],B[i]
            if not 600<=c[0]<=900: continue
            for side in (1,-1):
                if side>0 and c[3]>a[2]: bot,top=a[2],c[3]; cl=c[4]; bh=b[2]; bc=b[4]
                elif side<0 and c[2]<a[3]: bot,top=c[2],a[3]; cl=c[4]; bh=b[3]; bc=b[4]
                else: continue
                rb=b[2]-b[3]
                if side*(cl-bc)<=0: ty='T3'
                elif side*(cl-bh)<=0: ty='T1'
                elif side*(cl-bh)>0.5*rb: ty='T2'
                else: ty='T2s'
                mid=(bot+top)/2; near=top if side>0 else bot; far=bot if side>0 else top
                fut=B[i+1:i+1+n]
                if len(fut)<n: continue
                touch=any((x[3]<=mid) if side>0 else (x[2]>=mid) for x in fut)
                fill=any((x[3]<far) if side>0 else (x[2]>far) for x in fut)
                mv=side*(fut[-1][4]-cl)
                D.setdefault((tf,ty,yr),[]).append((touch,fill,mv))
                t0=c[0]+tf
                if ty=='T2':
                    stop=far; e=cl
                    if side*(e-stop)>=0.5:
                        for rt in (1,2):
                            px=ex(m,side,e,stop,e+side*rt*abs(e-stop),t0)
                            TR.setdefault((tf,'T2',rt,yr),[]).append((side*(px-e)-0.5)/abs(e-stop))
                if ty=='T3':
                    for k in range(i+1,min(i+7,len(B))):
                        if (B[k][4]<far) if side>0 else (B[k][4]>far):
                            e=B[k][4]; sd=-side
                            stop=top if side>0 else bot
                            if sd*(e-stop)>=0.5:
                                for rt in (1,2):
                                    px=ex(m,sd,e,stop,e+sd*rt*abs(e-stop),B[k][0]+tf)
                                    TR.setdefault((tf,'T3-IFVG',rt,yr),[]).append((sd*(px-e)-0.5)/abs(e-stop))
                            break
print("type   tf | year  n     touch50%  fill%   avg move 60m (pts, + = FVG direction)")
for k in sorted(D):
    v=D[k]; mv=[x[2] for x in v]; se=st.stdev(mv)/math.sqrt(len(mv))
    print(f"{k[1]:4s} {k[0]:3d}m | {k[2]} n={len(v):5d} touch={100*sum(x[0] for x in v)/len(v):5.1f} fill={100*sum(x[1] for x in v)/len(v):5.1f} move={st.mean(mv):+.2f} (t={st.mean(mv)/se:+.1f})")
print("\ntrades (R after 0.5 pt cost, all signals, not one per day)")
for k in sorted(TR):
    v=TR[k]; mu=st.mean(v); se=st.stdev(v)/math.sqrt(len(v))
    print(f"{k[1]:8s} {k[0]:2d}m {k[2]}R {k[3]} n={len(v):5d} R={mu:+.3f} t={mu/se:+.1f}")
