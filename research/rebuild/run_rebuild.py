#!/usr/bin/env python3
"""Frozen multi-asset SPX direction rebuild test. See PROTOCOL.md."""
import json, math, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
import numpy as np
import pandas as pd
import requests
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
SYMBOLS = ['^GSPC','ES=F','NQ=F','SPY','QQQ','^VIX','^VIX1D','^TNX','DX-Y.NYB','CL=F','GC=F',
           'AAPL','MSFT','NVDA','AMZN','META','GOOGL','AVGO','BRK-B','JPM','TSLA']
MEGA = SYMBOLS[-10:]
CORE = ['^GSPC','ES=F','NQ=F','SPY','QQQ','^VIX','^VIX1D','^TNX','DX-Y.NYB','CL=F','GC=F']

def fetch():
    DATA.mkdir(parents=True, exist_ok=True)
    meta = {}
    s = requests.Session()
    s.headers['User-Agent'] = 'Mozilla/5.0 (research; delayed data)'
    for sym in SYMBOLS:
        path = DATA / (sym.replace('^','').replace('=','_').replace('-','_') + '.json')
        if not path.exists():
            url = f'https://query1.finance.yahoo.com/v8/finance/chart/{quote(sym, safe="")}?range=60d&interval=5m&includePrePost=false'
            r = s.get(url, timeout=30)
            r.raise_for_status()
            path.write_bytes(r.content)
            meta[sym] = {'requested_at_utc': datetime.now(timezone.utc).isoformat(), 'status': r.status_code, 'bytes': len(r.content)}
            time.sleep(0.35)
        else:
            meta[sym] = {'cached': True, 'bytes': path.stat().st_size}
    (ROOT/'fetch_meta.json').write_text(json.dumps(meta, indent=2))
    return meta

def load(sym):
    path = DATA / (sym.replace('^','').replace('=','_').replace('-','_') + '.json')
    raw = json.loads(path.read_text())
    res = raw['chart']['result'][0]
    q = res['indicators']['quote'][0]
    df = pd.DataFrame({'ts': pd.to_datetime(res['timestamp'], unit='s', utc=True),
                       'open': q['open'], 'high': q['high'], 'low': q['low'],
                       'close': q['close'], 'volume': q.get('volume')})
    df = df.dropna(subset=['open','high','low','close']).drop_duplicates('ts').set_index('ts').sort_index()
    # Yahoo timestamp labels bar start; convert index to bar end.
    df.index = df.index + pd.Timedelta(minutes=5)
    return df

def build():
    bars = {s: load(s) for s in SYMBOLS}
    spx = bars['^GSPC'].copy()
    spx['ny'] = spx.index.tz_convert('America/New_York')
    spx['date'] = spx['ny'].dt.date
    spx['mins'] = spx['ny'].dt.hour*60 + spx['ny'].dt.minute
    d = spx[(spx.mins >= 600) & (spx.mins <= 900)].copy()  # decision at bar end 10:00-15:00
    feats = pd.DataFrame(index=d.index)
    for sym in CORE:
        c = bars[sym]['close'].reindex(d.index).ffill(limit=2)
        for k in [1,3,6,12]:
            feats[f'{sym}_ret{k*5}'] = np.log(c / c.shift(k))
    mega_ret = []
    for sym in MEGA:
        c = bars[sym]['close'].reindex(d.index).ffill(limit=2)
        mega_ret.append(np.log(c / c.shift(3)))
    mega_ret = pd.DataFrame(mega_ret).T
    feats['breadth_mean15'] = mega_ret.mean(axis=1)
    feats['breadth_frac_pos15'] = (mega_ret > 0).mean(axis=1)
    rng = d['high'] - d['low']
    feats['range_ratio'] = rng / rng.shift(1).rolling(12).mean()
    r1 = np.log(d['close']/d['close'].shift(1))
    feats['ret_z'] = r1 / r1.shift(1).rolling(12).std()
    # SPY session VWAP proxy, aligned to decision bars.
    spy = bars['SPY'].reindex(d.index)
    tmp = pd.DataFrame({'date': d['date'], 'pv': spy['close']*spy['volume'], 'v': spy['volume'], 'c': spy['close']})
    vwap = tmp.groupby('date').apply(lambda x: x['pv'].cumsum()/x['v'].cumsum())
    if isinstance(vwap.index, pd.MultiIndex):
        vwap.index = vwap.index.get_level_values(1)
    feats['spy_vwap_dist'] = np.log(tmp['c'] / vwap.reindex(d.index))
    for sym in ['SPY','QQQ','ES=F','NQ=F']:
        v = bars[sym]['volume'].reindex(d.index).replace(0, np.nan)
        feats[f'{sym}_vol_z'] = np.log1p(v) - np.log1p(v.shift(1).rolling(12).median())
    feats['mins_since_open'] = (d['mins'] - 570) / 390
    # Entry next bar open; exit close 30m after entry start = decision +35m bar end.
    entry = spx['open'].shift(-1).reindex(d.index)
    exit_ = spx['close'].shift(-7).reindex(d.index)
    # Require same session for exit.
    exit_date = pd.Series(spx['date'].shift(-7).values, index=spx.index).reindex(d.index)
    ok_exit = exit_date == d['date']
    y = np.sign(np.log(exit_/entry))
    out = feats.copy()
    out['date'] = d['date']; out['entry'] = entry; out['exit'] = exit_; out['y'] = y
    out['mom15'] = feats['^GSPC_ret15']
    out = out[ok_exit].replace([np.inf,-np.inf], np.nan).dropna()
    out = out[out.y != 0]
    return out, list(feats.columns)

def trades(df, direction):
    rows=[]; last=None
    for ts,row in df.iterrows():
        if last is not None and ts < last + pd.Timedelta(minutes=30):
            continue
        side = direction.loc[ts]
        if side == 0 or pd.isna(side):
            continue
        gross = side * (row.exit - row.entry)
        rows.append({'ts':ts,'date':str(row.date),'side':int(side),'gross':float(gross),
                     'correct':bool(side == row.y)})
        last = ts
    return pd.DataFrame(rows)

def summarize(tr, label):
    if tr.empty:
        return {'label':label,'n':0}
    nets = {c: tr.gross - c for c in [0.5,1.0,2.0]}
    rng = np.random.default_rng(18)
    by = [g.gross.values - 1.0 for _,g in tr.groupby('date')]
    boots=[]
    for _ in range(5000):
        sample = [by[i] for i in rng.integers(0,len(by),len(by))]
        boots.append(np.concatenate(sample).mean())
    sess = tr.assign(net=tr.gross-1).groupby('date').net.sum()
    pos = sess[sess>0].sum()
    return {'label':label,'n':int(len(tr)),'sessions':int(tr.date.nunique()),
            'accuracy':float(tr.correct.mean()),
            'mean_net_0.5':float(nets[0.5].mean()),'mean_net_1':float(nets[1.0].mean()),
            'mean_net_2':float(nets[2.0].mean()),'total_net_1':float(nets[1.0].sum()),
            'bootstrap95_mean_net_1':[float(np.quantile(boots,.025)),float(np.quantile(boots,.975))],
            'largest_positive_session_share':float(sess.max()/pos) if pos>0 else None,
            'session_net_1':{str(k):float(v) for k,v in sess.items()}}

def main():
    meta = fetch()
    df, cols = build()
    dates = sorted(df.date.unique())
    folds=[]; pred = pd.Series(0,index=df.index,dtype=float); prob=pd.Series(np.nan,index=df.index)
    for start in range(25, len(dates), 5):
        test_dates = dates[start:start+5]
        train_dates = dates[:start]
        train = df[df.date.isin(train_dates)].copy()
        # Embargo: drop last 30m of final train session.
        last_day = train_dates[-1]
        cutoff = train[train.date==last_day].index.max() - pd.Timedelta(minutes=30)
        train = train[~((train.date==last_day)&(train.index>cutoff))]
        test = df[df.date.isin(test_dates)]
        model = make_pipeline(StandardScaler(), LogisticRegression(C=0.1, class_weight='balanced', max_iter=1000))
        model.fit(train[cols], (train.y>0).astype(int))
        ptr = model.predict_proba(train[cols])[:,1]
        thr = float(np.quantile(np.maximum(ptr,1-ptr), .80))
        p = model.predict_proba(test[cols])[:,1]
        prob.loc[test.index]=p
        conf=np.maximum(p,1-p)
        side=np.where(conf>=thr, np.where(p>=.5,1,-1), 0)
        pred.loc[test.index]=side
        folds.append({'test_dates':[str(x) for x in test_dates],'train_sessions':len(train_dates),
                      'threshold':thr,'selected_raw':int((side!=0).sum())})
    test_all = df[df.date.isin(dates[25:])]
    model_tr = trades(test_all, pred.loc[test_all.index])
    mom_tr = trades(test_all, np.sign(test_all.mom15))
    long_tr = trades(test_all, pd.Series(1,index=test_all.index))
    # Fold stability for model trades.
    fold_means=[]
    for f in folds:
        sub=model_tr[model_tr.date.isin(f['test_dates'])] if not model_tr.empty else model_tr
        fold_means.append(float((sub.gross-1).mean()) if len(sub) else None)
    result={'fetch_meta':meta,'sessions_total':len(dates),'date_range':[str(dates[0]),str(dates[-1])],
            'test_sessions':len(dates[25:]),'decision_rows':len(df),'test_rows':len(test_all),
            'features':cols,'folds':folds,'fold_mean_net_1':fold_means,
            'model':summarize(model_tr,'model_abstain80'),
            'momentum_baseline':summarize(mom_tr,'momentum15'),
            'always_long_baseline':summarize(long_tr,'always_long')}
    m=result['model']
    result['gate']={
      'n>=50':m.get('n',0)>=50,'accuracy>=55%':m.get('accuracy',0)>=.55,
      'mean_net_1>0':m.get('mean_net_1',-1)>0,
      'bootstrap_lower>0':m.get('bootstrap95_mean_net_1',[-1])[0]>0,
      'positive_folds>=60%':(np.mean([x is not None and x>0 for x in fold_means])>=.6),
      'session_concentration<=50%':(m.get('largest_positive_session_share') or 1)<=.5}
    result['gate']={k:bool(v) for k,v in result['gate'].items()}
    result['gate']['pass']=bool(all(result['gate'].values()))
    (ROOT/'result.json').write_text(json.dumps(result,indent=2,ensure_ascii=False))
    model_tr.to_csv(ROOT/'model_trades.csv',index=False)
    print(json.dumps(result,indent=2,ensure_ascii=False))

if __name__=='__main__':
    main()
