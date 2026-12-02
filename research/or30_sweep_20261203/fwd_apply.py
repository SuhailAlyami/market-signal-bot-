import pandas as pd, numpy as np
df=pd.read_pickle('/home/claude/bt/fwd_gspc5m.pkl')
df=df.resample('5min').agg({'open':'first','high':'max','low':'min','close':'last'}).dropna()
COST=0.5; out=[]
for D,b in df.groupby(df.index.normalize()):
    orr=b.between_time('09:30','09:55')
    if len(orr)<6: continue
    hi,lo=orr.high.max(),orr.low.min()
    w=b[b.index>=D+pd.Timedelta('10h')]
    runhi,runlo=-np.inf,np.inf; lastbull=lastbear=None; sig=None
    for t,x in w.iterrows():
        if t>D+pd.Timedelta('11h30m'): break
        runhi=max(runhi,x.high); runlo=min(runlo,x.low)
        if runhi>hi and x.close<hi: sig=(-1,t,x.close,runhi,lastbull is not None and x.close<lastbull); break
        if runlo<lo and x.close>lo: sig=(1,t,x.close,runlo,lastbear is not None and x.close>lastbear); break
        if x.close>x.open: lastbull=x.open
        if x.close<x.open: lastbear=x.open
    if not sig: out.append(dict(date=D.date(),signal='none')); continue
    d,t,e,stop,cisd=sig; risk=abs(e-stop)
    if not cisd: out.append(dict(date=D.date(),signal='sweep, no CISD')); continue
    if risk<1: out.append(dict(date=D.date(),signal='risk<1')); continue
    tg=e+d*2*risk; res=None; ex=None
    for t2,x in b[b.index>t].iterrows():
        if (x.low<=stop if d>0 else x.high>=stop): res=-1;ex=t2;break
        if (x.high>=tg if d>0 else x.low<=tg): res=2;ex=t2;break
    if res is None: ex=b.index[-1]; res=d*(b.close.iloc[-1]-e)/risk
    out.append(dict(date=D.date(),signal='TRADE',dir='CALL' if d>0 else 'PUT',time=t.strftime('%H:%M'),entry=round(e,2),stop=round(stop,2),target=round(tg,2),risk=round(risk,2),R=round(res,2),Rnet=round(res-COST/risk,2),exit=ex.strftime('%H:%M')))
o=pd.DataFrame(out); o.to_csv('/home/claude/bt/forward_or30_cisd.csv',index=False)
print(o.signal.value_counts().to_dict())
t=o[o.signal=='TRADE']; print(t.to_string(index=False))
r=t.Rnet; n=len(r)
print(f"\nn={n} win={(t.R>0).mean()*100:.0f}% avgR gross={t.R.mean():+.3f} net={r.mean():+.3f} ±{1.96*r.std()/np.sqrt(n):.3f} total net={r.sum():+.2f}R")
eq=r.cumsum(); print('maxDD', round((eq-eq.cummax()).min(),2))
