import pandas as pd, numpy as np, sys
sys.path.insert(0,'/home/claude/bt'); from or30_feats import run
S=pd.read_pickle('/home/claude/bt/SPX500_USD.pkl'); S.index=S.index.tz_localize(None)
m=S.index.hour*60+S.index.minute; S=S[(m>=570)&(m<960)]
c=S.groupby(S.index.normalize()).size(); good=c[c>=370].index
S=S[S.index.normalize().isin(good)]
b5=S.resample('5min').agg({'open':'first','high':'max','low':'min','close':'last'}).dropna()
h=run(b5); h.to_pickle('/home/claude/bt/or30_hist.pkl')
F=pd.read_pickle('/home/claude/bt/fwd_gspc5m.pkl').resample('5min').agg({'open':'first','high':'max','low':'min','close':'last'}).dropna()
f=run(F); f.to_pickle('/home/claude/bt/or30_fwd.pkl'); print(len(h),len(f))
