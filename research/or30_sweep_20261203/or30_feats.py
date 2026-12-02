import pandas as pd, numpy as np
def run(df5, prevclose_map=None, COST=0.5):
    out=[]; days=list(df5.groupby(df5.index.normalize())); pc=None; pdr=None
    for D,b in days:
        orr=b.between_time('09:30','09:55')
        if len(orr)<6: pc=b.close.iloc[-1]; continue
        hi,lo=orr.high.max(),orr.low.min(); op=b.open.iloc[0]
        w=b[b.index>=D+pd.Timedelta('10h')]
        runhi,runlo=-np.inf,np.inf; lastbull=lastbear=None; sig=None
        for t,x in w.iterrows():
            if t>D+pd.Timedelta('11h30m'): break
            runhi=max(runhi,x.high); runlo=min(runlo,x.low)
            if runhi>hi and x.close<hi: sig=(-1,t,x.close,runhi,lastbull is not None and x.close<lastbull); break
            if runlo<lo and x.close>lo: sig=(1,t,x.close,runlo,lastbear is not None and x.close>lastbear); break
            if x.close>x.open: lastbull=x.open
            if x.close<x.open: lastbear=x.open
        if sig and sig[4] and abs(sig[2]-sig[3])>=1:
            d,t,e,stop,_=sig; risk=abs(e-stop); tg=e+d*2*risk; res=None
            for t2,x in b[b.index>t].iterrows():
                if (x.low<=stop if d>0 else x.high>=stop): res=-1;break
                if (x.high>=tg if d>0 else x.low<=tg): res=2;break
            if res is None: res=d*(b.close.iloc[-1]-e)/risk
            orw=hi-lo
            out.append(dict(date=D,dir=d,R=res,Rnet=res-COST/risk,
              mins=(t-D).seconds//60-600, risk_or=risk/orw if orw>0 else np.nan,
              gap=d*((op-pc)/orw) if pc and orw>0 else np.nan,       # gap in trade direction (in OR widths)
              open_vs_or=d*((e-(hi+lo)/2)/orw) if orw>0 else np.nan,
              orw_pct=orw/op*100, dow=D.weekday(),
              prevday=d*np.sign(pc-pdr) if pc and pdr else np.nan))
        pdr=b.open.iloc[0] if len(b) else None; pc=b.close.iloc[-1]
    return pd.DataFrame(out)
