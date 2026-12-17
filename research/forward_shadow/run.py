"""Forward (shadow) test of the frozen rules on data collected after the freeze date, from a checkout of the
data/spx-collection branch. Prints a JSON summary; writes nothing. Usage: run.py DATA_DIR [--since 2026-12-04]."""
import argparse, csv, glob, gzip, json, math, os, random, statistics as st, sys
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


# Evaluation amendment frozen 2026-12-18, before any promotion decision in
# this checkout: the original summary promoted on gross R even though the
# underlying rules subtract only 0.5 point in `points` and EXPVIX models only
# 0.6 point of spread.  Promotion now requires trades dated on/after the
# amendment, at least ten sessions, and a session-cluster bootstrap lower
# bound above zero after an additional 1.0-point cost stress.  Earlier trades
# remain reported as legacy evidence and cannot promote a rule.
EVALUATION_AMENDMENT_DATE = '2026-12-18'
PROMOTE_MIN_SESSIONS = 10
COST_STRESS_POINTS = 1.0


def _net_r(trade):
    """R after the extra cost stress, or None when risk/premium is absent."""
    points = trade.get('points')
    if not isinstance(points, (int, float)) or not math.isfinite(points):
        return None
    premium = trade.get('premium')
    if isinstance(premium, (int, float)) and math.isfinite(premium) and premium > 0:
        return (points - COST_STRESS_POINTS) / premium
    entry, stop = trade.get('entry'), trade.get('stop')
    if all(isinstance(x, (int, float)) and math.isfinite(x) for x in (entry, stop)):
        risk = abs(entry - stop)
        if risk > 0:
            return (points - COST_STRESS_POINTS) / risk
    return None


def _session_cluster_ci(trades, values, *, samples=2000, seed=20261218):
    """Deterministic session bootstrap; trades from one session stay together."""
    by_day = {}
    for trade, value in zip(trades, values):
        by_day.setdefault(trade.get('day'), []).append(value)
    days = [day for day in by_day if day]
    if len(days) < 2:
        return None
    rng = random.Random(seed)
    means = []
    for _ in range(samples):
        picked = []
        for _day in days:
            picked.extend(by_day[rng.choice(days)])
        means.append(st.mean(picked))
    means.sort()
    return [round(means[int(0.025 * (samples - 1))], 3),
            round(means[int(0.975 * (samples - 1))], 3)]


def summary(trades):
    if not trades:
        return dict(n=0, verdict=f'COLLECTING (0/{PROMOTE_N})',
                    evaluation_amendment=EVALUATION_AMENDMENT_DATE)
    R = [t['R'] for t in trades]; m = st.mean(R)
    se = st.stdev(R)/math.sqrt(len(R)) if len(R) > 1 else float('inf')
    legacy_verdict = ('PROMOTE' if len(R) >= PROMOTE_N and m-1.96*se > 0 else
                      'DROP' if len(R) >= PROMOTE_N else f'COLLECTING ({len(R)}/{PROMOTE_N})')
    eligible = [t for t in trades
                if isinstance(t.get('day'), str) and t['day'] >= EVALUATION_AMENDMENT_DATE
                and _net_r(t) is not None]
    net_r = [_net_r(t) for t in eligible]
    sessions = {t['day'] for t in eligible}
    net_ci = _session_cluster_ci(eligible, net_r)
    if (len(eligible) >= PROMOTE_N and len(sessions) >= PROMOTE_MIN_SESSIONS
            and net_ci is not None and net_ci[0] > 0):
        verdict = 'PROMOTE'
    elif len(eligible) >= PROMOTE_N and len(sessions) >= PROMOTE_MIN_SESSIONS:
        verdict = 'DROP'
    else:
        verdict = f'COLLECTING ({len(eligible)}/{PROMOTE_N})'
    return dict(n=len(R), avg_R=round(m, 3), ci95=[round(m-1.96*se, 3), round(m+1.96*se, 3)],
                win_pct=round(100*sum(r > 0 for r in R)/len(R)),
                avg_points=round(st.mean(t['points'] for t in trades), 2),
                legacy_gross_verdict=legacy_verdict,
                evaluation_amendment=EVALUATION_AMENDMENT_DATE,
                cost_stress_points=COST_STRESS_POINTS,
                promotion_eligible_n=len(eligible),
                promotion_sessions=len(sessions),
                avg_net_R_after_cost_stress=round(st.mean(net_r), 3) if net_r else None,
                net_R_session_cluster_ci95=net_ci,
                verdict=verdict)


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
