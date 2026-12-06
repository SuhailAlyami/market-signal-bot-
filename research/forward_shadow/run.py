"""Forward (shadow) test of the frozen rules on data collected after the freeze date, from a checkout of the
data/spx-collection branch. Prints a JSON summary; writes nothing. Usage: run.py DATA_DIR [--since 2026-12-04]."""
import argparse, csv, glob, gzip, json, math, os, statistics as st, sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rules  # noqa: E402

NY = ZoneInfo('America/New_York')
FREEZE = '2026-12-04'
PROMOTE_N = 30


def spx_sessions(data_dir):
    SS = json.load(open(os.path.join(data_dir, 'sessions.json')))
    out = {}
    for d, v in SS.items():
        m = {}
        for x in csv.DictReader(v['csv'].splitlines()):
            h, mm = x['time'].split(':')
            m[int(h)*60+int(mm)] = (float(x['open']), float(x['high']), float(x['low']), float(x['close']))
        if len(m) >= 200:
            out[d] = m
    return out


def es_bars15(data_dir):
    one = {}
    for f in sorted(glob.glob(os.path.join(data_dir, 'minute1', 'ES_F', '*.json.gz'))):
        r = json.load(gzip.open(f))['chart']['result'][0]; q = r['indicators']['quote'][0]
        for i, t in enumerate(r.get('timestamp') or []):
            v = (q['open'][i], q['high'][i], q['low'][i], q['close'][i])
            if None not in v:
                one[t] = v
    b15 = {}
    for t in sorted(one):
        x = datetime.fromtimestamp(t, timezone.utc).astimezone(NY); k = x.replace(minute=x.minute//15*15, second=0)
        o, h, l, c = one[t]
        if k in b15:
            p = b15[k]; b15[k] = (p[0], max(p[1], h), min(p[2], l), c)
        else:
            b15[k] = (o, h, l, c)
    return [(k, *b15[k]) for k in sorted(b15)]


def minute_by_day(data_dir, sym):
    """Yahoo 1m payloads in minute1/<sym>/ -> {NY date: {minute_of_day: (o, h, l, c)}} for 09:30-16:00."""
    out = {}
    for f in sorted(glob.glob(os.path.join(data_dir, 'minute1', sym, '*.json.gz'))):
        r = json.load(gzip.open(f))['chart']['result'][0]; q = r['indicators']['quote'][0]
        for i, t in enumerate(r.get('timestamp') or []):
            v = (q['open'][i], q['high'][i], q['low'][i], q['close'][i])
            if None in v:
                continue
            x = datetime.fromtimestamp(t, timezone.utc).astimezone(NY); k = x.hour*60+x.minute
            if 570 <= k < 960:
                out.setdefault(x.date().isoformat(), {})[k] = v
    return out


def summary(trades):
    if not trades:
        return dict(n=0)
    R = [t['R'] for t in trades]; m = st.mean(R); se = st.pstdev(R)/math.sqrt(len(R)) if len(R) > 1 else float('inf')
    return dict(n=len(R), avg_R=round(m, 3), ci95=[round(m-1.96*se, 3), round(m+1.96*se, 3)],
                win_pct=round(100*sum(r > 0 for r in R)/len(R)), avg_points=round(st.mean(t['points'] for t in trades), 2),
                verdict=('PROMOTE' if len(R) >= PROMOTE_N and m-1.96*se > 0 else
                         'DROP' if len(R) >= PROMOTE_N else f'COLLECTING ({len(R)}/{PROMOTE_N})'))


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('data_dir'); ap.add_argument('--since', default=FREEZE)
    a = ap.parse_args(argv)
    allspx = spx_sessions(a.data_dir); ds = sorted(allspx)
    spx = {d: m for d, m in allspx.items() if d > a.since}
    res = {'since': a.since, 'spx_sessions': sorted(spx)}
    for name, fn in (('ENGULF', rules.engulf), ('FVG50', rules.fvg50)):
        tr = [t for d in sorted(spx) for t in fn(d, spx[d])]
        res[name] = dict(summary(tr), trades=tr)
    tr = [t for p, d in zip(ds, ds[1:]) if d > a.since for t in rules.lrun(d, allspx[d], allspx[p])]
    res['LRUN'] = dict(summary(tr), trades=tr)
    vix, v1d = minute_by_day(a.data_dir, 'VIX'), minute_by_day(a.data_dir, 'VIX1D')
    tr = [t for d in sorted(spx) for t in rules.expvix(d, spx[d], vix.get(d, {}),
                                                        (v1d.get(d, {}).get(570) or (None,))[0])]
    res['EXPVIX'] = dict(summary(tr), trades=tr)
    es = rules.asia4h(es_bars15(a.data_dir))
    tr = [t for t in es if t['day'] > a.since]
    res['ASIA4H'] = dict(summary(tr), trades=tr)
    print(json.dumps(res, indent=1))
    return res


if __name__ == '__main__':
    main()
