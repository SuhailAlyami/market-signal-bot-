"""0DTE implied vs realized, 10:30 -> close. Implied ATM straddle (approx) = S * VIX1D/100 * sqrt(tau) * sqrt(2/pi),
tau = minutes to 16:00 / 525600 (CBOE VIX-style annualization; an assumption). Realized = |close - S(10:30)| (Dukascopy 1m).
Reports ratio realized/implied overall, by year, and by explosion-risk flag (walk-forward, from riskflags.json).
Ratio < 1 => an ATM 0DTE straddle seller would have collected more than the move on average (before spread/fees)."""
import json, gzip, csv, glob, os, sys, math, statistics as st
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
NY = ZoneInfo('America/New_York'); S = sys.argv[1]
r = json.load(open(f'{S}/data/vix1d_1h.json'))['chart']['result'][0]; q = r['indicators']['quote'][0]
v = {}
for i, t in enumerate(r['timestamp']):
    d = datetime.fromtimestamp(t, timezone.utc).astimezone(NY)
    if d.hour == 9 and d.minute == 30 and q['close'][i]: v[d.date().isoformat()] = q['close'][i]   # value at 10:30
flags = json.load(open(f'{S}/riskflags.json'))
rows = []
for f in sorted(glob.glob(f'{S}/duka/data/archive/dukascopy/spx_history/GSPC/*.csv.gz')):
    day = os.path.basename(f)[:10]
    if day not in v: continue
    b = {}
    for x in csv.DictReader(gzip.open(f, 'rt')):
        t = datetime.fromisoformat(x['timestamp']).astimezone(NY); b[t.hour*60+t.minute] = float(x['Close'])
    if 629 not in b or 959 not in b: continue
    s = b[629]; tau = (960-630)/525600
    imp = s*v[day]/100*math.sqrt(tau)*math.sqrt(2/math.pi); real = abs(b[959]-s)
    rows.append((day, imp, real, flags.get(day)))
def rep(name, xs):
    if not xs: return
    imp = [x[1] for x in xs]; real = [x[2] for x in xs]
    pnl = [i - r_ for _, i, r_, _ in xs]   # short straddle at fair 'implied', settle at |move|, no spread
    m = st.mean(pnl); se = st.pstdev(pnl)/math.sqrt(len(pnl))
    print(f'{name:22s} n={len(xs):3d} implied {st.mean(imp):5.1f} realized {st.mean(real):5.1f} ratio {sum(real)/sum(imp):.2f} | seller avg {m:+5.1f} pts CI [{m-1.96*se:+5.1f},{m+1.96*se:+5.1f}] worst {min(pnl):+6.1f} | moves>implied {100*sum(r_>i for _,i,r_,_ in xs)/len(xs):.0f}%')
rep('all', rows)
for y in ('2025', '2026'): rep(y, [x for x in rows if x[0].startswith(y)])
rep('risk high', [x for x in rows if x[3] is True]); rep('risk normal', [x for x in rows if x[3] is False])
