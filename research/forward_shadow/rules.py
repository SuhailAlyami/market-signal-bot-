"""Frozen, pre-registered rules for the forward (shadow) test. Do not change parameters: any change restarts the test.
Frozen 2026-12-05. Research only: no alerts, no orders.

1. ENGULF  (research/engulf_sweep_20261204): SPX 15m, sweep of the lowest low / highest high of the previous 5 bars and
   a close beyond the previous bar's high/low (body in the trade direction); entry = limit at the engulfing bar's 50%
   within 6 bars; stop beyond the engulfing bar; target 1.5R; exit after 4 bars (60 min). Signals 10:00-15:00 NY.
2. FVG50   (research/fvg50_20261205): SPX 15m regular FVG (3rd bar closes inside the 2nd bar's wick), entry on a
   rejection close at the gap 50% within 6 bars, stop gap edge, target the extreme since bar 2, exit after 4 bars.
3. ASIA4H  (research/h4open_20261205): ES=F 15m, bias = colour of the 18:00-22:00 NY (Asia) 4H candle; inside the
   06-10 and 10-14 NY 4H candles: beyond the 4H open on the discount side, then a close beyond the high/low of the 3 bars
   before the extreme; stop = extreme; target 2R; exit at the end of the next 4H candle.
4. LRUN    (research/liquidity_run_20261205, frozen 2026-12-05): SPX 5m, first close beyond the prior-day high/low
   (previous close not beyond; break bar starts 10:20-14:30) and a regular FVG (bars a,b,c with b = break bar or the
   next bar) whose gap contains that level; limit at the gap 50% live from the close of bar c for 30 min; stop = low
   (long) / high (short) of bar a; target 1R; exit after 60 min. Fill and exit on 1m bars, stop in the fill minute =
   loss, target not counted in the fill minute. First filled trade per day.
5. EXPVIX  (research/explosion_detect_20261206, frozen 2026-12-06): SPX 5m bar closing 10:00-15:00 NY beyond the
   high/low of the previous 12 bars, with range >= 2x their mean range (acceleration), while the VIX 5m bar of the same
   minutes moved against the break (falls on an up-break). Trade = buy the ATM 0DTE option in the break direction at
   that close, valued with the Bachelier model s = 0.037*S*VIX1D_open/100/0.798*sqrt(minutes_to_16:00/330), 0.3 pt per
   side, exit 30 min later. R = P&L / premium paid; points = option P&L. Modelled, not traded prices. Every signal.
Bars are dicts {minute_of_day_NY: (o, h, l, c)} per session (SPX) or a sorted list of (datetime_NY, o, h, l, c) (ES).
Each rule returns trades: dict(day, side, entry, stop, target, exit, R, points)."""
import math
from datetime import timedelta

COST = 0.5


def agg(m, start, end, tf):
    out = []
    for s in range(start, end, tf):
        g = [m[q] for q in range(s, min(s+tf, end)) if q in m]
        if g:
            out.append((s, g[0][0], max(y[1] for y in g), min(y[2] for y in g), g[-1][3]))
    return out


def _exit(B, k0, side, e, stop, tgt, hold, skip_target_first=False):
    px = None
    for q in range(k0, min(k0+hold, len(B))):
        b = B[q]
        if (b[3] <= stop) if side > 0 else (b[2] >= stop):
            return stop
        if not (skip_target_first and q == k0) and ((b[2] >= tgt) if side > 0 else (b[3] <= tgt)):
            return tgt
        px = b[4]
    return px if px is not None else e


def _trade(day, side, e, stop, tgt, px):
    risk = abs(e-stop)
    return dict(day=day, side=side, entry=round(e, 2), stop=round(stop, 2), target=round(tgt, 2), exit=round(px, 2),
                R=round(side*(px-e)/risk, 3), points=round(side*(px-e)-COST, 2))


def engulf(day, m):
    B = agg(m, 570, 960, 15); out = []; j = 5
    while j < len(B)-1:
        t, o, h, l, c = B[j]
        if not 600 <= t <= 900:
            j += 1; continue
        prv = B[j-5:j]; p = B[j-1]
        side = 1 if (l < min(b[3] for b in prv) and c > p[2] and c > o) else \
            -1 if (h > max(b[2] for b in prv) and c < p[3] and c < o) else 0
        if not side:
            j += 1; continue
        stop = l if side > 0 else h; e = (h+l)/2; k0 = None
        for k in range(j+1, min(j+7, len(B))):
            if (B[k][3] <= e) if side > 0 else (B[k][2] >= e):
                k0 = k; break
        if k0 is None or abs(e-stop) <= 0.5:
            j += 1; continue
        tgt = e+side*1.5*abs(e-stop)
        out.append(_trade(day, side, e, stop, tgt, _exit(B, k0, side, e, stop, tgt, 4, skip_target_first=True)))
        j = k0+4
    return out


def fvg50(day, m):
    B = agg(m, 570, 960, 15); out = []; i = 2
    while i < len(B)-1:
        if not 600 <= B[i][0] <= 900:
            i += 1; continue
        a, b, c = B[i-2], B[i-1], B[i]; done = None
        for side in (1, -1):
            if side > 0 and c[3] > a[2] and c[4] <= b[2]:
                bot, top = a[2], c[3]
            elif side < 0 and c[2] < a[3] and c[4] >= b[3]:
                bot, top = c[2], a[3]
            else:
                continue
            mid = (bot+top)/2; ext = max(b[2], c[2]) if side > 0 else min(b[3], c[3])
            for k in range(i+1, min(i+7, len(B))):
                o, h, l, cl = B[k][1:]
                ext = max(ext, h) if side > 0 else min(ext, l)
                if (cl < bot) if side > 0 else (cl > top):
                    break
                if (l <= mid and cl > o) if side > 0 else (h >= mid and cl < o):
                    stop = bot if side > 0 else top
                    if (ext-cl)*side <= 0.5 or (cl-stop)*side <= 0.5:
                        break
                    px = _exit(B, k+1, side, cl, stop, ext, 4)
                    out.append(_trade(day, side, cl, stop, ext, px)); done = k+4; break
            if done:
                break
        i = (done if done else i)+1
    return out


def _h4_key(t):
    h = t.hour
    s = 18 if 18 <= h < 22 else 22 if (h >= 22 or h < 2) else 2 if h < 6 else 6 if h < 10 else 10 if h < 14 else 14
    base = t.replace(hour=s, minute=0, second=0, microsecond=0)
    return base-timedelta(days=1) if (s == 22 and h < 2) else base


def asia4h(bars15):
    """bars15: sorted [(datetime_NY, o, h, l, c)] of ES 15m bars (24h)."""
    C = {}
    for b in bars15:
        if b[0].hour != 17:
            C.setdefault(_h4_key(b[0]), []).append(b)
    ks = sorted(C); out = []
    for i in range(1, len(ks)-1):
        k = ks[i]
        if k.hour not in (6, 10):
            continue
        asia = [x for x in ks[:i] if x.hour == 18 and k-x < timedelta(hours=17)]
        if not asia:
            continue
        A = C[asia[-1]]; side = 1 if A[-1][4] > A[0][1] else -1
        B = C[k]; op = B[0][1]; tr = None
        for j in range(3, len(B)):
            seg = B[:j]
            if side > 0:
                li = min(range(len(seg)), key=lambda z: seg[z][3]); lo = seg[li][3]
                if lo < op and li >= 2 and B[j][4] > max(x[2] for x in seg[max(0, li-3):li+1]) and B[j][3] > lo:
                    tr = (j, B[j][4], lo); break
            else:
                hi = max(range(len(seg)), key=lambda z: seg[z][2]); hv = seg[hi][2]
                if hv > op and hi >= 2 and B[j][4] < min(x[3] for x in seg[max(0, hi-3):hi+1]) and B[j][2] < hv:
                    tr = (j, B[j][4], hv); break
        if not tr or abs(tr[1]-tr[2]) < 0.5:
            continue
        j, e, stop = tr; tgt = e+side*2*abs(e-stop); rest = B[j+1:]+C[ks[i+1]]
        px = rest[-1][4] if rest else e
        for z in rest:
            if (z[3] <= stop) if side > 0 else (z[2] >= stop):
                px = stop; break
            if (z[2] >= tgt) if side > 0 else (z[3] <= tgt):
                px = tgt; break
        out.append(_trade(k.date().isoformat(), side, e, stop, tgt, px))
    return out


def lrun(day, m, prev):
    """prev = the previous session's minute dict (for the prior-day high/low)."""
    PH = max(b[1] for b in prev.values()); PL = min(b[2] for b in prev.values())
    B = agg(m, 570, 960, 5)
    for j in range(10, len(B)-3):
        if not 600 <= B[j][0] <= 870:
            continue
        for side in (1, -1):
            L = PH if side > 0 else PL
            if not ((B[j][4] > L >= B[j-1][4]) if side > 0 else (B[j][4] < L <= B[j-1][4])):
                continue
            for b in (j, j+1):
                a, c = B[b-1], B[b+1]
                if side > 0 and c[3] > a[2] and a[2] <= L <= c[3]:
                    e, stop = (a[2]+c[3])/2, a[3]; break
                if side < 0 and c[2] < a[3] and c[2] <= L <= a[3]:
                    e, stop = (a[3]+c[2])/2, a[2]; break
            else:
                continue
            if (e-stop)*side < 0.5:
                continue
            tgt = e+side*abs(e-stop); t0 = c[0]+5
            fm = next((q for q in range(t0, min(t0+30, 960)) if q in m and
                       ((m[q][2] <= e) if side > 0 else (m[q][1] >= e))), None)
            if fm is None:
                continue
            px = e
            for q in range(fm, min(fm+60, 960)):
                z = m.get(q)
                if not z:
                    continue
                if (z[2] <= stop) if side > 0 else (z[1] >= stop):
                    px = stop; break
                if q > fm and ((z[1] >= tgt) if side > 0 else (z[2] <= tgt)):
                    px = tgt; break
                px = z[3]
            return [_trade(day, side, e, stop, tgt, px)]
    return []


def _N(z):
    return 0.5*(1+math.erf(z/math.sqrt(2)))


def opt_value(S, X, s, d):
    """Bachelier value of a call (d=1) or put (d=-1) with remaining 1-sd move s points."""
    if s <= 1e-9:
        return max(0.0, d*(S-X))
    z = d*(S-X)/s
    return d*(S-X)*_N(z)+s*math.exp(-z*z/2)/math.sqrt(2*math.pi)


def _sig(S, v1d, t):
    return 0.037*S*v1d/100/0.798*math.sqrt(max(960-t, 0)/330)


def expvix(day, m, vix, v1d_open):
    """m: SPX minute dict; vix: VIX minute dict (same layout); v1d_open: VIX1D at 09:30."""
    if not v1d_open or not vix:
        return []
    B = agg(m, 570, 960, 5); V = {b[0]: b for b in agg(vix, 570, 960, 5)}; out = []
    for i in range(12, len(B)):
        t, o, h, l, c = B[i]
        if not 600 <= t <= 900:
            continue
        prev = B[i-12:i]; hi = max(b[2] for b in prev); lo = min(b[3] for b in prev)
        d = 1 if c > hi else -1 if c < lo else 0
        vb = V.get(t)
        if not d or (h-l) < 2*sum(b[2]-b[3] for b in prev)/12 or not vb or d*(vb[4]-vb[1]) >= 0:
            continue
        t0, t1 = t+5, min(t+35, 955)
        z = m.get(t1-1) or m.get(t1-2)
        if not z:
            continue
        p0 = opt_value(c, c, _sig(c, v1d_open, t0), d)+0.3
        p1 = opt_value(z[3], c, _sig(c, v1d_open, t1), d)-0.3
        out.append(dict(day=day, side=d, entry=round(c, 2), stop=None, target=None, exit=round(z[3], 2),
                        premium=round(p0, 2), R=round((p1-p0)/p0, 3), points=round(p1-p0, 2)))
    return out
