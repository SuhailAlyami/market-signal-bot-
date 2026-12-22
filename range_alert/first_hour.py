"""SPX update after the first hour (10:30 New York): where the day's high and low will likely end up, and the risk of a
big move for the rest of the day. Research: research/boom_20261124/first_hour.py (SPX hourly; parameters fitted on
Dec 2023 - Dec 2024, percentages below measured on 461 untouched sessions 2025-01 .. 2026-11-13).
m = prev_close * VIX_prev / 100 / sqrt(252), the same expected-move unit as daily_range.py.
"""
import json
import math
import os
import sys
from datetime import datetime, time as dtime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from daily_range import CAL, NY, RIYADH, DataUnavailable, closes, last_close, send, yahoo_chart  # noqa: E402
from spx_spot import spot_line  # noqa: E402

EXT_UP = (0.289, 0.594)     # train quantiles q70, q90 of (day high - first-hour high)/m
EXT_DN = (0.294, 0.736)     # train quantiles q70, q90 of (first-hour low - day low)/m
COV_UP = (75, 95)           # test coverage of those levels
COV_DN = (74, 92)
P_BREAK_UP, P_BREAK_DN = 64, 57   # test: P(day high > first-hour high), P(day low < first-hour low)
P_ONE_HOLDS = 76                  # test: at least one first-hour extreme is the day's extreme
R1_CUTS = (0.339, 0.472)          # train terciles of first-hour range / m
BIG_RATES = (14, 21, 29)          # test: P(|close - 10:30 price| >= 0.5 m) for small / mid / wide first hour
BIG_K = 0.5
# VIX1D (Cboe 1-day implied volatility) at 10:30 NY, terciles fixed on 2025, rates measured on 2026 (untouched):
# move from the 10:30 price to the close >= 25 pts / >= 50 pts, and median rest-of-day high-low range.
# research/explosion_vix1d_20261201: log-correlation with the rest-of-day range 0.70 (VIX: 0.54).
V1D_CUTS = (9.36, 12.79)
V1D_RATES = ((29, 3, 39), (39, 17, 50), (62, 34, 71))   # (P>=25 pts %, P>=50 pts %, median range pts) per tercile


def vix1d_now(now, max_age_min=30, chart=None):
    """Latest ^VIX1D value from a 5-minute bar of the same NY session, at most max_age_min old at `now`.
    Returns None (the line is omitted) on stale, previous-session, missing or failed data."""
    if now.tzinfo is None:          # a naive datetime is taken as UTC (build() always passes an aware one)
        now = now.replace(tzinfo=timezone.utc)
    try:
        r = (chart or yahoo_chart)('^VIX1D', 'interval=5m&range=1d')
        session = now.astimezone(NY).date()
        bars = [(datetime.fromtimestamp(t, timezone.utc), c) for t, c in zip(r['timestamp'], r['indicators']['quote'][0]['close'])
                if c and datetime.fromtimestamp(t, timezone.utc) <= now]
        if not bars:
            return None
        t, c = bars[-1]
        if t.astimezone(NY).date() != session or (now - t).total_seconds() > max_age_min*60:
            print('VIX1D_STALE', t.isoformat(), file=sys.stderr)
            return None
        return c
    except Exception as e:  # noqa: BLE001  (optional line)
        print('VIX1D_UNAVAILABLE', e, file=sys.stderr)
        return None


def vix1d_line(v):
    if v is None:
        return []
    t = 0 if v < V1D_CUTS[0] else (1 if v < V1D_CUTS[1] else 2)
    p25, p50, med = V1D_RATES[t]
    label = ('هادئ', 'متوسط', 'مرتفع ⚡⚡')[t]
    return [f"💥 تقلب اليوم (آخر قراءة VIX1D متاحة {v:.1f}، متأخرة/غير موثقة): {label} — تاريخيًا (2026) حركة ≥25 نقطة حتى الإغلاق في {p25}% من الجلسات، "
            f"و≥50 نقطة في {p50}%، والمدى المتبقي الوسيط ~{med} نقطة."]


def first_hour_bars(session):
    """5-minute ^GSPC bars of the first hour (09:30-10:25 starts). Raises DataUnavailable unless all 12 are present."""
    r = yahoo_chart('^GSPC', 'interval=5m&range=1d')
    q = r['indicators']['quote'][0]
    bars = []
    for i, t in enumerate(r['timestamp']):
        x = datetime.fromtimestamp(t, timezone.utc).astimezone(NY)
        if x.date() == session and dtime(9, 30) <= x.time() < dtime(10, 30) and None not in (q['high'][i], q['low'][i], q['close'][i]):
            bars.append((x, q['high'][i], q['low'][i], q['close'][i]))
    if len(bars) != 12 or [b[0].hour*60+b[0].minute for b in bars] != list(range(570, 630, 5)):
        raise DataUnavailable(f'first hour incomplete: {len(bars)}/12 five-minute bars')
    return bars


def levels(h1, l1, last, m):
    r1 = (h1-l1)/m
    tier = 0 if r1 < R1_CUTS[0] else (1 if r1 < R1_CUTS[1] else 2)
    return {'h1': h1, 'l1': l1, 'last': last, 'm': m, 'r1': r1,
            'up': [h1+k*m for k in EXT_UP], 'dn': [l1-k*m for k in EXT_DN],
            'big_tier': tier, 'big_rate': BIG_RATES[tier], 'big_pts': BIG_K*m}


def message(session, lv, bar_time, v1d=None, now=None, spot=None):
    tier = ('منخفض', 'عادي', 'مرتفع ⚡')[lv['big_tier']]
    age_text = 'غير متاح' if now is None else f"{max(0, int((now.astimezone(timezone.utc)-bar_time.astimezone(timezone.utc)).total_seconds()//60))} دقيقة"
    return "\n".join([
        f"⏱️ SPX بعد الساعة الأولى — {session.isoformat()}",
        f"الساعة الأولى: أعلى {lv['h1']:,.0f} | أدنى {lv['l1']:,.0f} | إغلاق 10:30 {lv['last']:,.0f}",
        *([spot_line(spot)] if spot_line(spot) else []),
        f"🔺 قمة اليوم: تتجاوز قمة الساعة الأولى {lv['h1']:,.0f} في {P_BREAK_UP}% من الجلسات تاريخيًا؛ "
        f"وتبقى ≤ {lv['up'][0]:,.0f} (+{lv['up'][0]-lv['h1']:.0f} عنها) في {COV_UP[0]}%، "
        f"و≤ {lv['up'][1]:,.0f} (+{lv['up'][1]-lv['h1']:.0f}) في {COV_UP[1]}%.",
        f"🔻 قاع اليوم: يكسر قاع الساعة الأولى {lv['l1']:,.0f} في {P_BREAK_DN}% من الجلسات تاريخيًا؛ "
        f"ويبقى ≥ {lv['dn'][0]:,.0f} (−{lv['l1']-lv['dn'][0]:.0f} عنه) في {COV_DN[0]}%، "
        f"و≥ {lv['dn'][1]:,.0f} (−{lv['l1']-lv['dn'][1]:.0f}) في {COV_DN[1]}%.",
        f"قد تُكسر القمة والقاع معًا في الجلسة نفسها؛ أحد الطرفين يبقى طرف اليوم في {P_ONE_HOLDS}% تاريخيًا.",
        f"حركة مطلقة من سعر 10:30 إلى الإغلاق ≥ {lv['big_pts']:.0f} نقطة (أي اتجاه): {tier} — حدثت في {lv['big_rate']}% تاريخيًا "
        f"(مدى الساعة الأولى {lv['r1']:.2f}× الحركة المتوقعة)",
        *vix1d_line(v1d),
        "",
        f"آخر شمعة {bar_time.strftime('%H:%M')} نيويورك = {bar_time.astimezone(RIYADH).strftime('%H:%M')} الرياض | "
        f"المصدر Yahoo ^GSPC 5m (متأخر/غير موثّق) | عمر آخر شمعة عند الإرسال {age_text}. نسب 2025–2026 خارج عينة التدريب، ليست ضمانًا ولا أمر دخول.",
    ])


def build(now=None, spot_fetcher=None):
    now = now or datetime.now(timezone.utc)
    ny = now.astimezone(NY)
    session = ny.date()
    if not CAL.is_session(session.isoformat()):
        return None
    if ny.time() < dtime(10, 32):
        return 'EARLY'
    if ny.time() > dtime(10, 45):  # fail closed: a 10:30 snapshot is not a current intraday signal later
        return 'LATE'
    bars = first_hour_bars(session)
    pc_date, pc = last_close('^GSPC', session)
    vix_date, vix = last_close('^VIX', session)
    prev_session = CAL.previous_session(session.isoformat()).date()
    if pc_date != prev_session or vix_date != prev_session:
        raise DataUnavailable(f'stale/mismatched daily closes: SPX {pc_date}, VIX {vix_date}, expected {prev_session}')
    m = pc*vix/100/math.sqrt(252)
    lv = levels(max(b[1] for b in bars), min(b[2] for b in bars), bars[-1][3], m)
    lv['vix1d'] = v1d = vix1d_now(now)
    spot = None
    if spot_fetcher is not None:  # one request; stale/429 readings are omitted, never retried
        try:
            spot = spot_fetcher()
        except Exception as e:  # noqa: BLE001  (context line only)
            print('SPOT_UNAVAILABLE', type(e).__name__, file=sys.stderr)
    print('FIRST_HOUR_JSON ' + json.dumps({'session': session.isoformat(), **lv}))
    return message(session, lv, bars[-1][0] + (bars[-1][0] - bars[-2][0]), v1d, now=now, spot=spot)


def score(fh, high, low, close):
    """Score a stored first-hour forecast against the session's final high/low/close."""
    return {'up70': high <= fh['up'][0], 'up90': high <= fh['up'][1], 'dn70': low >= fh['dn'][0], 'dn90': low >= fh['dn'][1],
            'big': abs(close - fh['last']) >= fh['big_pts'], 'tier': fh['big_tier']}


def record_lines(fh_dir, spx, target):
    """Evening lines: today's first-hour forecast scored, plus the cumulative live record vs the promised rates."""
    import glob
    from promotion import wilson
    if not fh_dir or not os.path.isdir(fh_dir):
        return []
    load = lambda d: json.loads(open(os.path.join(fh_dir, f'{d}.json')).read())
    days = sorted(os.path.basename(f)[:-5] for f in glob.glob(os.path.join(fh_dir, '*.json')))
    hist = [score(load(d), spx[d][1], spx[d][2], spx[d][3]) for d in days if d in spx and d <= target]
    if not hist:
        return []
    ok = lambda b: '✅' if b else '❌'
    out = []
    if target in days and target in spx:
        t = score(load(target), spx[target][1], spx[target][2], spx[target][3])
        out.append(f"⏱️ تنبؤ الساعة الأولى (✅ = بقي الطرف داخل المستوى): القمة المرجّحة {ok(t['up70'])} الأقصى {ok(t['up90'])} | "
                   f"القاع المرجّح {ok(t['dn70'])} الأقصى {ok(t['dn90'])} | حركة كبيرة بعدها: {'حدثت' if t['big'] else 'لم تحدث'}")
    n = len(hist)
    parts = []
    for key, claim, name in (('up70', COV_UP[0], 'القمة المرجّحة'), ('up90', COV_UP[1], 'القمة القصوى'),
                             ('dn70', COV_DN[0], 'القاع المرجّح'), ('dn90', COV_DN[1], 'القاع الأقصى')):
        k = sum(h[key] for h in hist)
        lo, hi = wilson(k, n)
        flag = '' if n < 20 or lo*100 <= claim <= hi*100 else ' ⚠️'
        parts.append(f"{name} {k}/{n} (الموعود {claim}%){flag}")
    out.append(f"📒 سجل الساعة الأولى ({n} جلسة): " + ' | '.join(parts))
    return out


if __name__ == '__main__':
    from spx_spot import fetch_spot
    try:
        msg = build(spot_fetcher=fetch_spot)
    except DataUnavailable as e:
        print('DATA_UNAVAILABLE', e)   # not marked sent: the next slot retries
        sys.exit(0)
    if msg in (None, 'EARLY', 'LATE'):
        print({None: 'NO_SESSION_TODAY', 'EARLY': 'TOO_EARLY', 'LATE': 'LATE_NOT_SENT'}[msg])
        sys.exit(0)
    print(msg)
    send(msg)
