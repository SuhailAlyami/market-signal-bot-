"""ICT CISD (owner's TikTok video, 2026-11-28). Rules fixed BEFORE running. SPX Dukascopy 1m, 2025-01..2026-11, 09:30-16:00 NY.
Primary timeframe 5m; 1m and 15m reported as robustness (same rules). Bullish (bearish mirrored):
 1 old low = lowest low of the previous 30 bars (excluding the 2 bars before s); old high = highest high of those 30 bars.
 2 sweep: bar s with low < old low (wick takes the old low).
 3 delivery: run of consecutive down candles (close<open) ending at s or at s-1; CISD line = open of its first candle.
 4 CISD: first bar c in s+1..s+10 closing above the CISD line, with no low below the sweep low before it.
 5 FVG: latest bullish gap in s..c (low[j+1] > high[j-1]); entry = limit at the gap top (low[j+1]); if none, skip.
 6 stop = sweep low; target = old high (video) [variant: 2R]. Skip if target is not above entry.
 Limit valid 12 bars; exit at 15:55 if still open; same-bar stop & target -> stop. Signals 10:00-15:00. No overlapping trades.
Cost 0.5 pt round trip. Baseline: random entries (same count, same risk sizes, 2R target)."""
import gzip, csv, glob, os, sys, random, statistics as st, math
from datetime import datetime
from zoneinfo import ZoneInfo
NY = ZoneInfo('America/New_York'); P, TF, TGT = sys.argv[1], int(sys.argv[2]), sys.argv[3]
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
def sim(m1, t0, entry, stop, tgt, d, valid, cost=0.5):
    R = abs(entry-stop); filled = False
    for m, o, h, l, c in m1:
        if m < t0: continue
        if m >= 955:
            return (d*(c-entry)/R - cost/R, m) if filled else (None, m)
        if not filled:
            if m >= t0+valid: return None, m
            if (d > 0 and l <= entry) or (d < 0 and h >= entry):
                filled = True
                if (d > 0 and l <= stop) or (d < 0 and h >= stop): return -1-cost/R, m
            continue
        if (d > 0 and l <= stop) or (d < 0 and h >= stop): return -1-cost/R, m
        if (d > 0 and h >= tgt) or (d < 0 and l <= tgt): return abs(tgt-entry)/R - cost/R, m
    return (None, 0) if not filled else (d*(m1[-1][4]-entry)/R - cost/R, 960)
trades, risks, days = [], [], []
for f in sorted(glob.glob(f'{P}/*.csv.gz')):
    day = os.path.basename(f)[:10]; m1 = load(f)
    if len(m1) < 350: continue
    days.append((day, m1)); B = agg(m1, TF); busy = 0
    for s in range(32, len(B)-2):
        if not (600 <= B[s][0] <= 900) or B[s][0] < busy: continue
        win = B[s-32:s-2]; olo = min(b[3] for b in win); ohi = max(b[2] for b in win)
        for d in (1, -1):
            o, h, l, c = B[s][1:]
            if d > 0 and not l < olo: continue
            if d < 0 and not h > ohi: continue
            down = (lambda b: b[4] < b[1]) if d > 0 else (lambda b: b[4] > b[1])
            e = s if down(B[s]) else s-1
            if not down(B[e]): continue
            k = e
            while k-1 >= 0 and down(B[k-1]): k -= 1
            line = B[k][1]; ext = l if d > 0 else h; cc = None
            for j in range(s+1, min(s+11, len(B))):
                if (d > 0 and B[j][3] < ext) or (d < 0 and B[j][2] > ext): break
                if (d > 0 and B[j][4] > line) or (d < 0 and B[j][4] < line): cc = j; break
            if cc is None: continue
            gap = None
            for j in range(s+1, cc+1):
                if j+1 > cc and j+1 >= len(B): break
                if j+1 > cc: break
                if d > 0 and B[j+1][3] > B[j-1][2]: gap = B[j+1][3]
                if d < 0 and B[j+1][2] < B[j-1][3]: gap = B[j+1][2]
            if gap is None: continue
            entry, stop = gap, ext
            if (entry-stop)*d <= 0.5: continue
            tgt = (ohi if d > 0 else olo) if TGT == 'old' else entry + d*2*abs(entry-stop)
            if (tgt-entry)*d <= 0: continue
            r, mend = sim(m1, B[cc][0]+TF, entry, stop, tgt, d, 12*TF)
            if r is not None:
                trades.append((day, r)); risks.append(abs(entry-stop)); busy = mend
            break
rng = random.Random(7); rnd = []
for _ in range(len(trades)):
    day, m1 = rng.choice(days); t0 = rng.randrange(600, 900); d = rng.choice((1, -1)); R = rng.choice(risks)
    px = [b for b in m1 if b[0] == t0]
    if not px: continue
    e = px[0][4]; r, _ = sim(m1, t0+1, e, e-d*R, e+d*2*R, d, 2) if False else sim(m1, t0, e, e-d*R, e+d*2*R, d, 2)
    if r is not None: rnd.append((day, r))
def rep(name, xs):
    for lab, sel in (('2025', lambda d: d < '2026'), ('2026', lambda d: d >= '2026')):
        v = [r for d, r in xs if sel(d)]
        if not v: continue
        m = st.mean(v); se = st.pstdev(v)/math.sqrt(len(v))
        print(f'  {name:7s} {lab}: n={len(v):4d} win {100*sum(r > 0 for r in v)/len(v):3.0f}% avg {m:+.2f}R CI [{m-1.96*se:+.2f},{m+1.96*se:+.2f}] total {sum(v):+.0f}R')
print(f'TF {TF}m target {TGT}: median risk {st.median(risks) if risks else 0:.1f} pts')
rep('CISD', trades); rep('random', rnd)
