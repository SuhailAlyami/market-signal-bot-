"""'Valid order block' with 6 rules (owner's TikTok video, 2026-11-29). Rules fixed BEFORE running. SPX Dukascopy 1m 2025-26,
09:30-16:00 NY; timeframes 5m (primary), 1m, 15m. Bullish (bearish mirrored). L = 10 bars.
 R1 OB = bearish candle k followed by a bullish candle (last opposite candle before the move).
 R2 zone = body only: top = open[k], bottom = close[k].
 R4 liquidity sweep: low[k] < min(low[k-L..k-1]).
 R3 MSS: within k+1..k+12 a bar j closes above the last 2-bar pivot high in k-L..k-1, with no close below low[k] first.
 R5 inducement FVG: a bullish gap (low[t+1] > high[t-1]) between k+1 and j+1.
 R6 liquidity on the way: after j, a 2-bar pivot low forms above the OB top and is broken before price returns to the OB.
 Entry = limit at OB top when price returns within 40 bars of j (and after R6); stop = low[k]; target 2R [variant: the
 highest high between j and the return]. Exit 15:55; same-bar stop & target = stop; entries 10:00-15:00; no overlap.
Cost 0.5 pt. Baseline: random entries, same count and risk sizes, 2R."""
import gzip, csv, glob, os, sys, random, statistics as st, math
from datetime import datetime
from zoneinfo import ZoneInfo
NY = ZoneInfo('America/New_York'); P, TF, TGT = sys.argv[1], int(sys.argv[2]), sys.argv[3]; L = 10
def load(f):
    out = []
    for r in csv.DictReader(gzip.open(f, 'rt')):
        t = datetime.fromisoformat(r['timestamp']).astimezone(NY); m = t.hour*60+t.minute
        if 570 <= m < 960: out.append((m, float(r['Open']), float(r['High']), float(r['Low']), float(r['Close'])))
    return out
def agg(bars, size):
    g = {}
    for b in bars: g.setdefault((b[0]-570)//size, []).append(b)
    return [(570+k*size, v[0][1], max(x[2] for x in v), min(x[3] for x in v), v[-1][4]) for k, v in sorted(g.items()) if len(v) >= size*0.8]
def sim(m1, t0, entry, stop, tgt, d, cost=0.5):
    """market-touch entry at minute t0 bar (already touched); then manage."""
    R = abs(entry-stop)
    for m, o, h, l, c in m1:
        if m < t0: continue
        if m >= 955: return d*(c-entry)/R - cost/R, m
        if (d > 0 and l <= stop) or (d < 0 and h >= stop): return -1-cost/R, m
        if m > t0 and ((d > 0 and h >= tgt) or (d < 0 and l <= tgt)): return abs(tgt-entry)/R - cost/R, m
    return d*(m1[-1][4]-entry)/R - cost/R, 960
trades, risks, days = [], [], []
for f in sorted(glob.glob(f'{P}/*.csv.gz')):
    day = os.path.basename(f)[:10]; m1 = load(f)
    if len(m1) < 350: continue
    days.append((day, m1)); B = agg(m1, TF); n = len(B); busy = 0
    H = lambda i: B[i][2]; Lo = lambda i: B[i][3]; O = lambda i: B[i][1]; C = lambda i: B[i][4]
    for k in range(L+2, n-3):
        if B[k][0] < busy: continue
        for d in (1, -1):
            hi = (lambda i: H(i)) if d > 0 else (lambda i: -Lo(i)); lo = (lambda i: Lo(i)) if d > 0 else (lambda i: -H(i))
            op = (lambda i: O(i)) if d > 0 else (lambda i: -O(i)); cl = (lambda i: C(i)) if d > 0 else (lambda i: -C(i))
            if not (cl(k) < op(k) and cl(k+1) > op(k+1)): continue                       # R1
            if not lo(k) < min(lo(i) for i in range(k-L, k)): continue                   # R4
            piv = [i for i in range(k-L+1, k-1) if hi(i) > hi(i-1) and hi(i) > hi(i+1)]
            if not piv: continue
            lvl = hi(piv[-1]); j = None
            for i in range(k+1, min(k+13, n)):
                if cl(i) < lo(k): break
                if cl(i) > lvl: j = i; break
            if j is None: continue                                                       # R3
            if not any(lo(t+1) > hi(t-1) for t in range(k+1, min(j+1, n-1))): continue  # R5
            top = op(k); stop = lo(k); r6 = False; peak = hi(j); entry_i = None; pl = None
            for i in range(j+1, min(j+41, n)):
                if pl is None and i-1 > j and lo(i-1) < lo(i-2) and lo(i-1) < lo(i) and lo(i-1) > top: pl = lo(i-1)
                if pl is not None and lo(i) < pl: r6 = True
                if lo(i) <= top:
                    if r6: entry_i = i
                    break
                peak = max(peak, hi(i))
            if entry_i is None or not (600 <= B[entry_i][0] <= 900): continue
            entry, stopp = d*top, d*stop
            if abs(entry-stopp) <= 0.5: continue
            tg = entry + d*2*abs(entry-stopp) if TGT == '2r' else d*peak
            if (tg-entry)*d <= 0: continue
            # minute-level: find first minute in the entry bar that touches the zone
            t0 = next((m for m, o_, h_, l_, c_ in m1 if B[entry_i][0] <= m < B[entry_i][0]+TF and ((d > 0 and l_ <= entry) or (d < 0 and h_ >= entry))), B[entry_i][0])
            r, mend = sim(m1, t0, entry, stopp, tg, d)
            trades.append((day, r)); risks.append(abs(entry-stopp)); busy = mend
            break
rng = random.Random(7); rnd = []
for _ in range(len(trades)):
    day, m1 = rng.choice(days); t0 = rng.randrange(600, 900); d = rng.choice((1, -1)); R = rng.choice(risks)
    px = [b for b in m1 if b[0] == t0]
    if not px: continue
    e = px[0][4]; r, _ = sim(m1, t0+1, e, e-d*R, e+d*2*R, d); rnd.append((day, r))
def rep(name, xs):
    for lab, sel in (('2025', lambda d: d < '2026'), ('2026', lambda d: d >= '2026')):
        v = [r for d, r in xs if sel(d)]
        if not v: print(f'  {name} {lab}: n=0'); continue
        m = st.mean(v); se = st.pstdev(v)/math.sqrt(len(v)) if len(v) > 1 else 0
        print(f'  {name:7s} {lab}: n={len(v):4d} win {100*sum(r > 0 for r in v)/len(v):3.0f}% avg {m:+.2f}R CI [{m-1.96*se:+.2f},{m+1.96*se:+.2f}] total {sum(v):+.0f}R')
print(f'TF {TF}m target {TGT}: median risk {st.median(risks) if risks else 0:.1f} pts')
rep('OB6', trades); rep('random', rnd)
