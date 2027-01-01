"""Pre-open SPX daily range alert (Telegram). Expected 1-day move = prior close x (VIX/100) / sqrt(252).
Historical coverage 2010-2026 (both daily high and low inside the band): +/-1 move 68.7%, +/-1.5 moves 90.1%.
No direction forecast: SPX closed up on 54.5% of days since 2010 (base rate, not a signal). Data: Yahoo daily (delayed)."""
import json
import math
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import exchange_calendars as xc

NY, RIYADH = ZoneInfo('America/New_York'), ZoneInfo('Asia/Riyadh')
CAL = xc.get_calendar('XNYS', start='2026-01-01', end='2027-12-31')


class DataUnavailable(Exception):
    """Yahoo did not answer after all retries; the run ends cleanly and a later run retries."""


def yahoo_chart(symbol, query, tries=4, sleep=time.sleep):
    """Yahoo chart JSON with retries across both public hosts (it returned 502s and read timeouts on 2026-11-19)."""
    last = None
    for i in range(tries):
        host = ('query1', 'query2')[i % 2]
        url = f'https://{host}.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol, safe="")}?{query}'
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; suhail-hunter-range-alert)'})
        try:
            return json.loads(urllib.request.urlopen(req, timeout=30).read())['chart']['result'][0]
        except (OSError, ValueError, KeyError, TypeError) as e:   # URLError/HTTPError/timeouts are OSError
            last = e
            print(f'YAHOO_RETRY {symbol} {host} {type(e).__name__}: {e}', file=sys.stderr, flush=True)
            if i < tries-1:
                sleep((5, 15, 30)[min(i, 2)])
    raise DataUnavailable(f'{symbol}: {last}')


def closes(symbol, before, rng='3mo'):
    r = yahoo_chart(symbol, f'interval=1d&range={rng}')
    rows = [(datetime.fromtimestamp(t, timezone.utc).astimezone(NY).date(), c)
            for t, c in zip(r['timestamp'], r['indicators']['quote'][0]['close']) if c]
    return [x for x in rows if x[0] < before]  # completed sessions only


def last_close(symbol, before):
    return closes(symbol, before)[-1]


def intraday_close(symbol, session_date):
    """Last 5m close of a completed session, for when Yahoo's daily row for it is null
    (2026-12-22: ^GSPC and ^VIX daily open/close both null, so the pre-open message
    fail-closed as DATA_UNAVAILABLE and never sent). Fail closed if no late bar."""
    r = yahoo_chart(symbol, 'interval=5m&range=5d')
    rows = [(datetime.fromtimestamp(t, timezone.utc).astimezone(NY), c)
            for t, c in zip(r['timestamp'], r['indicators']['quote'][0]['close']) if c]
    day = [x for x in rows if x[0].date() == session_date]
    if not day or (day[-1][0].hour, day[-1][0].minute) < (15, 50):
        raise DataUnavailable(f'{symbol}: no late 5m bar on {session_date}')
    return day[-1][1]


def realized_vol_21(rows):
    """Annualized close-to-close volatility (%) over the last 21 completed sessions (known before the open)."""
    px = [c for _, c in rows[-22:]]
    rets = [math.log(b/a) for a, b in zip(px, px[1:])]
    return math.sqrt(sum(x*x for x in rets)*252/len(rets))*100


def options_cost_line(vix, rv):
    """VIX minus trailing realized vol. Long-run mean of VIX minus subsequent realized vol, 1990-2026: +4.1 points."""
    p = vix-rv
    label = 'مرتفعة: المشتري يدفع علاوة أعلى من المعتاد' if p > 4.1 else ('عادية' if p >= 0 else 'رخيصة نسبيًا: التقلب الفعلي أعلى من المسعّر')
    return f"تكلفة الأوبشن: VIX {vix:.1f} مقابل تقلب فعلي (21 يوم) {rv:.1f} ← الفارق {p:+.1f} نقطة — {label}"


# Reach probabilities from the open, in units of m (expected 1-day move). k values calibrated on 2010-2019;
# percentages measured on 1727 untouched sessions 2020-01 .. 2026-11-13 (branch research/demark-20261115, research/demark_20261115/minreach.py).
MOVE_FROM_OPEN = [(0.1, 85, 80), (0.25, 63, 60), (0.5, 37, 36)]   # (k, P(high >= open+k*m) %, P(low <= open-k*m) %)
EITHER_SIDE = [(0.25, 96), (0.5, 69)]                              # (k, P(at least one side reaches k*m) %)


def move_lines(m):
    """Arabic lines: how far from the open price usually travels. Direction is not predicted."""
    return ["من سعر الافتتاح (نسب 2020–2026):",
            *[f"• {k*m:.0f} نقطة في اتجاه واحد على الأقل: {p}%" for k, p in EITHER_SIDE],
            *[f"• القمة ≥ الافتتاح +{k*m:.0f}: {ph}% | القاع ≤ الافتتاح −{k*m:.0f}: {pl}%" for k, ph, pl in MOVE_FROM_OPEN],
            "الاتجاه غير معروف مسبقًا، وأسعار الأوبشن تسعّر هذه الحركة عادةً."]


# The daily call. Anchored on the previous close so it is known before the open. k values calibrated on
# 2010-2019; hit rates measured on 1727 untouched sessions 2020-01 .. 2026-11-13 (branch research/demark-20261115,
# research/demark_20261115/minreach.py, anchor pc, p=0.7). Direction: always "up", the best-measured call.
K_HIGH, HIT_HIGH = 0.174, 72     # P(day high >= prev_close + K_HIGH*m)
K_LOW, HIT_LOW = 0.11, 69        # P(day low  <= prev_close - K_LOW*m)
UP_RATE = 54                     # % of sessions closing above the previous close (2010-2026)
RANGE_RATE = 69                  # % of sessions whose high and low both stay within prev_close +- m


def call_levels(pc, m):
    return {'high': pc+K_HIGH*m, 'low': pc-K_LOW*m, 'max_high': pc+m, 'min_low': pc-m}


# Direction from the overnight futures move. g = (implied pre-open level - prev_close) / m. P(close > prev close) per
# bucket, measured on 1726 untouched sessions 2020-01 .. 2026-11-13 with the 09:30 open as the proxy for the pre-open
# level (branch research/gap-direction-20261117, gapdir.py). Sign of the gap: 71% correct vs 54% for always-up.
GAP_BUCKETS = [(-9e9, -0.5, 10), (-0.5, -0.2, 26), (-0.2, -0.05, 40), (-0.05, 0.05, 49),
               (0.05, 0.2, 66), (0.2, 0.5, 76), (0.5, 9e9, 89)]
# Reach from the open (same test sessions): high >= open + k*m / low <= open - k*m.
OPEN_LEVELS = [(0.1, 85, 80), (0.25, 63, 60)]


# What a trade entered AT THE OPEN earns: P(close > open) per gap bucket, same 1726 test sessions (gapdir_result.txt,
# "close vs OPEN"). The bucket confidence above is close vs PREVIOUS close, which the gap itself mostly explains
# and which nobody can buy. Both are shown so the 90% is never mistaken for the tradable odds.
OPEN_BUCKETS = [(-9e9, -0.5, 41), (-0.5, -0.2, 49), (-0.2, 0.2, 54), (0.2, 0.5, 60), (0.5, 9e9, 61)]


def open_odds(g):
    """(P(close > open) %, P(close < open) %) for a gap of g expected moves."""
    for lo, hi, p in OPEN_BUCKETS:
        if lo <= g < hi:
            return p, 100-p


# Conditional trade of the day (research/gap_trade_20261124). If SPX OPENS at least 0.5 m beyond the previous close,
# trade in the gap direction at the open and exit at the close; otherwise no trade. Threshold chosen on 2010-2019.
# 2020-2026 test on the index: 274 trades, 59% wins, +8.7 pt/trade after 1 pt cost (95% CI +2.5..+14.9).
# BUT on SPY (tradable) 2024-2026: 52% wins, -2.2 pt/trade; on SPX entered at 10:30: -4.2. The index edge is mostly
# the opening-print artifact. Status: UNPROVEN, scored live every evening. 0DTE ATM options lost in the model (-2.4 pt).
TRADE_K = 0.5


def trade_plan(pc, m):
    return {'k': TRADE_K, 'long_above': pc+TRADE_K*m, 'short_below': pc-TRADE_K*m}


def reversal_line(rows, gate=None):
    """Conditional close-time line when the last two SPX closes fell: a third lower close is the reversal setup
    (promotion.reversal_record). Hidden automatically once the live record marks it FAILED."""
    if len(rows) < 3 or not (rows[-1][1] < rows[-2][1] < rows[-3][1]):
        return []
    status = (gate or {}).get('reversal', {}).get('status', 'TESTING')
    if status == 'FAILED':
        return []
    head = '🔁 إشارة ارتداد' + (' (مثبتة حيًا)' if status == 'PROVEN' else '')
    return [f"{head}: إن أغلق اليوم تحت {rows[-1][1]:,.0f} (ثالث هبوط متتالٍ) ← شراء عند الإغلاق والخروج عند إغلاق الغد.",
            "   تاريخيًا 1990–2026 ربحت 57–64% في كل عقد (متوسط +0.06 إلى +0.23 من الحركة المتوقعة). "
            "تفوقها على مجرد الشراء ضعيف في العقود الهادئة. تُقاس حيًا."]


def trade_lines(t, gate=None):
    """Lines for the conditional trade. gate = promotion.evaluate(...) result; its status is decided automatically."""
    status = (gate or {}).get('trade', {}).get('status', 'TESTING')
    rec = (gate or {}).get('trade', {})
    if status == 'FAILED':
        return [f"🎯 صفقة الفجوة أُوقفت تلقائيًا: خسرت في السجل الحي ({rec['wins']}/{rec['n']} رابحة، "
                f"{rec['total']:+,} نقطة على SPY)."]
    levels = [f"• افتتاح ≥ {t['long_above']:,.0f} ← شراء عند الافتتاح، خروج عند الإغلاق",
              f"• افتتاح ≤ {t['short_below']:,.0f} ← بيع عند الافتتاح، خروج عند الإغلاق",
              "• بينهما ← لا صفقة"]
    if status == 'PROVEN':
        return [f"🎯 التوصية (مثبتة في السجل الحي: {rec['wins']}/{rec['n']} رابحة، متوسط {rec['avg']:+} نقطة):",
                *levels, "التنفيذ على المؤشر نفسه (SPY/MES/ES)، لا بشراء أوبشن 0DTE."]
    return ["🎯 صفقة اليوم المشروطة (اختبار حي، غير مثبتة):", *levels,
            "الدليل: المؤشر 2020–2026 ربح 59% (+8.7 نقطة/صفقة)، لكن SPY الفعلي 2024–2026 خسر −2.2. "
            "بحجم صغير فقط، وليس بشراء أوبشن 0DTE (خاسر في النموذج)."]


STRONG = 74   # bucket confidence from which the direction is a real call (|gap| >= 0.2 m); below it, near a coin toss


def strength(conf):
    if conf >= 85:
        return 'قوي جدًا'
    if conf >= STRONG:
        return 'قوي'
    return 'ضعيف: حركة ليلية صغيرة، قريب من التخمين'


def gap_direction(g):
    """(key, Arabic label, confidence %) for a gap measured in units of m."""
    for lo, hi, p_up in GAP_BUCKETS:
        if lo <= g < hi:
            if p_up >= 55:
                return 'up', 'صاعد 📈', p_up
            if p_up <= 45:
                return 'down', 'هابط 📉', 100-p_up
            return 'flat', 'محايد ↔️', max(p_up, 100-p_up)


def es_move(session, now):
    """ES futures change since the previous session's close bar, from Yahoo 5m bars (about 10 min delayed).
    Returns (fraction, bar time) or None if unavailable or completed-bar age > 20 min."""
    prev = CAL.previous_session(session.isoformat())
    ref_t = CAL.session_close(prev).to_pydatetime() - timedelta(minutes=5)
    # range=1mo, not 5d: Yahoo returns meta with NO timestamp/candles for =F symbols at range=5d
    # (verified live 2027-01-01; same defect fixed in collect_shadow.py on 2026-12-31). At 5d this
    # silently fell back to the 54% always-up base call on 2026-12-31 while ES was -0.39% pre-open
    # (gap bucket: down 74%) and SPX closed -65.8. Do not shorten the range.
    r = yahoo_chart('ES=F', 'interval=5m&range=1mo&includePrePost=true', tries=2)
    bars = [(datetime.fromtimestamp(t, timezone.utc), c)
            for t, c in zip(r.get('timestamp') or [], r['indicators']['quote'][0]['close']) if c]
    ref = [c for t, c in bars if t <= ref_t]
    # Completed bars only (timestamp labels bar START): taking t <= now grabs the still-forming bar,
    # whose age now-(t+5m) is negative, so a FRESH feed always returned None and only a 5-25 min
    # delayed one worked. Same completed-bar rule as month_end_last10.live_price.
    last = [(t, c) for t, c in bars if t + timedelta(minutes=5) <= now]
    if not ref or not last or not timedelta(0) <= now - (last[-1][0] + timedelta(minutes=5)) <= timedelta(minutes=20) or last[-1][0] <= ref_t:
        return None
    return last[-1][1]/ref[-1]-1, last[-1][0]


def gap_call(pc, m, move):
    a = pc*(1+move)
    key, label, conf = gap_direction((a-pc)/m)
    return {'method': 'gap', 'anchor': a, 'direction': key, 'label': label, 'conf': conf,
            'levels': [{'k': k, 'high': a+k*m, 'low': a-k*m, 'p_high': ph, 'p_low': pl} for k, ph, pl in OPEN_LEVELS],
            'range': [pc-m, pc+m]}


def bias_line(c, up_o, dn_o):
    """Bias from the gap bucket. Percentages are historical frequencies (2020-2026 test sessions),
    not calibrated probabilities for today: tradable = close vs OPEN, conf = close vs PREVIOUS close."""
    if c['direction'] == 'flat':
        return (f"الانحياز: محايد ↔️ — تاريخيًا إغلاق فوق الافتتاح {up_o}% / تحته {dn_o}% "
                f"(فجوة صغيرة، قريب من التخمين)")
    tradable = up_o if c['direction'] == 'up' else dn_o
    side = 'فوق' if c['direction'] == 'up' else 'تحت'
    # A directional label with near-coin-toss open odds (e.g. down at 51%) must say so in the same line,
    # or the larger previous-close figure reads as a tradable edge it is not.
    weak = '، قريب من التخمين من الافتتاح' if tradable <= 54 else ''
    return (f"الانحياز: {c['label']} — إغلاق {side} الافتتاح {tradable}% تاريخيًا{weak}؛ "
            f"و{side} إغلاق أمس {c['conf']}% (أثر الفجوة أساسًا، ليست ميزة دخول من الافتتاح)")


def reach_line(levels):
    """High/low reach levels from the expected open. Both sides can print in the same session."""
    l1, l2 = levels
    anchor = (l1['high']+l1['low'])/2
    return (f"النطاق من الافتتاح المتوقع {anchor:,.0f} (تكرار تاريخي 2020–2026): "
            f"قمة ≥ {l1['high']:,.0f} (+{l1['high']-anchor:.0f}) في {l1['p_high']}% من الجلسات، "
            f"و≥ {l2['high']:,.0f} (+{l2['high']-anchor:.0f}) في {l2['p_high']}% | "
            f"قاع ≤ {l1['low']:,.0f} (−{anchor-l1['low']:.0f}) في {l1['p_low']}%، "
            f"و≤ {l2['low']:,.0f} (−{anchor-l2['low']:.0f}) في {l2['p_low']}% "
            f"— قد تتحقق القمة والقاع في الجلسة نفسها، فليستا بديلين. "
            f"إن اختلف الافتتاح الفعلي عن المتوقع تُزاح المستويات بنفس الفرق.")


def invalidation_line(direction, pc):
    """The bias rests on the overnight gap sign; an actual open back through the previous close voids it."""
    if direction == 'up':
        return f"إلغاء الانحياز: افتتاح فعلي عند/تحت إغلاق أمس {pc:,.0f} يلغي قراءة الفجوة الصاعدة."
    if direction == 'down':
        return f"إلغاء الانحياز: افتتاح فعلي عند/فوق إغلاق أمس {pc:,.0f} يلغي قراءة الفجوة الهابطة."
    return "إلغاء الانحياز: لا انحياز أصلًا؛ القرار للتنبيه فقط."


# Dealer gamma (SqueezeMetrics daily GEX, prior session). research/gex_20261201: terciles fixed on 2011-2018, explosion-day
# rates (|C-O| >= 0.75 m) on untouched 2019-2026. Adds to VIX: walk-forward AUC 0.591 -> 0.650.
GEX_URL = 'https://squeezemetrics.com/monitor/static/DIX.csv'
GEX_CUTS = (1.56e9, 2.71e9)
GEX_TIERS = (('neg', 'سالبة ⚡⚡', 36), ('low', 'منخفضة ⚡', 34), ('mid', 'متوسطة', 22), ('high', 'مرتفعة — تهدئة عادةً', 15))


def gex_tier(g):
    if g < 0:
        return GEX_TIERS[0]
    return GEX_TIERS[1] if g < GEX_CUTS[0] else (GEX_TIERS[2] if g < GEX_CUTS[1] else GEX_TIERS[3])


def gex_prev(session, fetch=None):
    """(date, gex) of the previous NYSE session from SqueezeMetrics, or None if missing/stale/unavailable."""
    import csv
    import io
    try:
        if fetch is None:
            req = urllib.request.Request(GEX_URL, headers={'User-Agent': 'Mozilla/5.0 (compatible; suhail-hunter-range-alert)'})
            text = urllib.request.urlopen(req, timeout=30).read().decode()
        else:
            text = fetch()
        prev = CAL.previous_session(session.isoformat()).date().isoformat()
        rows = {r['date']: float(r['gex']) for r in csv.DictReader(io.StringIO(text)) if r.get('gex')}
        return (prev, rows[prev]) if prev in rows else None
    except Exception as e:  # noqa: BLE001  (optional line)
        print('GEX_UNAVAILABLE', e, file=sys.stderr)
        return None


# FOMC decision days (second day of each meeting), federalreserve.gov/monetarypolicy/fomccalendars.htm, read 2026-12-04.
FOMC_DAYS = frozenset((
    '2025-01-29', '2025-03-19', '2025-05-07', '2025-06-18', '2025-07-30', '2025-09-17', '2025-10-29', '2025-12-10',
    '2026-01-28', '2026-03-18', '2026-04-29', '2026-06-17', '2026-07-29', '2026-09-16', '2026-10-28', '2026-12-09',
    '2027-01-27', '2027-03-17', '2027-04-28', '2027-06-09', '2027-07-28', '2027-09-15', '2027-10-27', '2027-11-17'))


def news_day(session):
    """'jobs' on the first Friday of a month (the usual US jobs-report day; the BLS calendar could not be read here, so
    it is a likely, not verified, date), 'fomc' on a Fed decision day, else None.
    2026-12-04 (owner): the morning text called a jobs-report day 'calm' and SPX fell ~100 pts. Close-to-close moves
    >= 0.75 m, 2019-26: high GEX 24% on other days vs 37% on first Fridays (n=57); low GEX 41% vs 55% (n=31)
    (research/straddle_gex_20261203/nfp.py). In 2012-18 the high-GEX difference was absent (18% vs 19%, n=26)."""
    if session.isoformat() in FOMC_DAYS:
        return 'fomc'
    if session.weekday() == 4 and session.day <= 7:
        return 'jobs'
    return None


def news_line(kind):
    if kind == 'jobs':
        return ["📰 غالبًا يوم تقرير الوظائف الأمريكي (8:30 نيويورك، قبل الافتتاح): الحركة القوية أكثر احتمالًا "
                "(37% مقابل 24% في أيام الغاما المرتفعة 2019–2026)، فلا تعتبره يومًا هادئًا."]
    if kind == 'fomc':
        return ["📰 يوم قرار الفيدرالي (14:00 نيويورك): تقلب مفاجئ ممكن بعد القرار."]
    return []


def gex_line(gx, m, news=None):
    if not gx:
        return []
    key, label, rate = gex_tier(gx[1])
    head = f"🧲 GEX الجلسة السابقة {gx[1]/1e9:+.1f} مليار ({label}؛ يقيس حجم الحركة لا اتجاهها): "
    # Definition is |close-open| >= 0.75m, NOT the intraday excursion: on 2026-12-31 the range was
    # 104.7 pts (open->low 96.4) yet |close-open| was 48.8 < 58, so the old wording read as refuted.
    big = f"إغلاق بعيد عن الافتتاح ≥ {0.75*m:.0f} نقطة (لا أقصى حركة داخل اليوم)"
    if key == 'high' and news:
        return [head + f"{big} حدثت في {rate}% من الجلسات العادية تاريخيًا (2019–2026)، لكن اليوم يوم أخبار؛ لا تعتبره هادئًا."]
    if key == 'high':
        return [head + f"{big} حدثت في {rate}% من الجلسات تاريخيًا (2019–2026)، مقابل 34–36% عند GEX المنخفضة."]
    if key == 'mid':
        return [head + f"{big} حدثت في {rate}% من الجلسات تاريخيًا (2019–2026)؛ 15% عند GEX المرتفعة و34–36% عند المنخفضة."]
    return [head + f"{big} حدثت في {rate}% من الجلسات تاريخيًا (2019–2026)، مقابل 15% عند GEX المرتفعة."]


def explosion_risk(session, anchor):
    """Explosion-day risk from the walk-forward model (explosion.py). None if the model or data is unavailable."""
    import explosion as X
    path = os.environ.get('EXPLOSION_MODEL') or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'explosion_model.json')
    model = json.loads(open(path).read())
    start = (session - timedelta(days=60)).isoformat()
    spx = X.yahoo_daily('^GSPC', start)
    vix = {d: v[3] for d, v in X.yahoo_daily('^VIX', start).items()}
    rows = [(d, *spx[d]) for d in sorted(spx) if d < session.isoformat() and d in vix]
    f, m = X.features(session.isoformat(), rows, vix, anchor=anchor)
    p = X.prob(model, f)
    key, label, rate = X.tier(model, p)
    return {'p': round(p, 4), 'tier': key, 'label': label, 'rate': rate, 'base_rate': model['base_rate'],
            'threshold_pts': round(model['k_explode']*m, 1), 'model_through': model['trained_through']}


def gamma_line(g):
    """Experimental, unproven: dealer gamma regime from gamma_radar/radar.py (assumed dealer positioning)."""
    state = 'سالب — صناع السوق يضخّمون الحركة' if g['regime'] == 'negative' else 'موجب — صناع السوق يهدّئون الحركة'
    parts = [f"🧪 رادار الغاما (تجريبي): {state}"]
    if g.get('flip'):
        parts.append(f"الانقلاب {g['flip']:,.0f}")
    if g.get('call_wall'):
        parts.append(f"مقاومة {g['call_wall']:,.0f}")
    if g.get('put_wall'):
        parts.append(f"دعم {g['put_wall']:,.0f}")
    out = ' | '.join(parts)
    if g.get('levels'):
        lv = '، '.join(f"{x['k']:,.0f}{'+' if x['gex_bn'] > 0 else '−'}" for x in g['levels'])
        out += f"\n   مستويات الغاما القريبة (+ تهدئة، − تسارع): {lv}"
    return out


def calendar_notes(session):
    """Arabic notes from the official NYSE calendar: early close today, market closed on the next weekday(s)."""
    notes = []
    close = CAL.session_close(session.isoformat()).to_pydatetime()
    if close.astimezone(NY).hour < 16:
        notes.append(f"⚠️ جلسة قصيرة: الإغلاق {close.astimezone(NY).strftime('%H:%M')} نيويورك = "
                     f"{close.astimezone(RIYADH).strftime('%H:%M')} الرياض")
    nxt = CAL.date_to_session((session+timedelta(days=1)).isoformat(), direction='next').date()
    closed = [session+timedelta(days=k) for k in range(1, (nxt-session).days) if (session+timedelta(days=k)).weekday() < 5]
    if closed:
        notes.append(f"🏖️ السوق مغلق (عطلة رسمية): {'، '.join(d.isoformat() for d in closed)} — الجلسة التالية {nxt.isoformat()}")
    return notes


def plan_lines(ex, session, gex_low=False):
    """Owner (2026-11-29): one short discipline plan for the day, from what held out of sample (no new claims).
    No generic size prescription: on explosion-risk days only the fact is flagged (moves >= the threshold are
    ~2x as likely, direction unknown). Entries only on the first live breakout alert with its stop: one trade a day."""
    high = (bool(ex) and ex.get('tier') != 'normal') or gex_low
    risk = 'اليوم أعنف من العادة تاريخيًا. ' if high else ''
    out = ["", "🧭 القرار:",
           f"• {risk}صفقة واحدة فقط إن جاء تنبيه اختراق: بمستوى إلغائه وهدفه المرجعيين دون تحريك، والتنبيه رصد لا أمر دخول.",
           "• لا تنبيه = لا صفقة."]
    if CAL.previous_session(session.isoformat()).month != session.month:
        out.append("• أول جلسة في الشهر: صعدت في ~60% من الحالات تاريخيًا مقابل ~54% عادةً؛ فرق صغير قريب من التخمين، لا يغيّر القرار وحده.")
    return out


def build(now=None, force=False):
    now = now or datetime.now(timezone.utc)
    today = now.astimezone(NY).date()
    if CAL.is_session(today.isoformat()):
        session = today
    elif force:
        session = CAL.date_to_session(today.isoformat(), direction='next').date()
    else:
        return None
    opening = CAL.session_open(session.isoformat()).to_pydatetime()
    if now > opening and not force:
        return 'LATE'   # a pre-open call that arrives after the open is useless; never send it unforced
    spx_rows = closes('^GSPC', session)
    (d, spx), (dv, vix) = spx_rows[-1], last_close('^VIX', session)
    prev_session = CAL.previous_session(session.isoformat()).date()
    prev_fallback = False
    if d != prev_session:
        spx = intraday_close('^GSPC', prev_session)
        spx_rows = spx_rows + [(prev_session, spx)]
        prev_fallback = True
    if dv != prev_session:
        vix = intraday_close('^VIX', prev_session)
        prev_fallback = True
    if prev_fallback:
        print(f'PREV_CLOSE_INTRADAY_FALLBACK {prev_session} SPX {spx} VIX {vix}', file=sys.stderr)
    rv = realized_vol_21(spx_rows)
    m = spx*vix/100/math.sqrt(252)
    late = now > opening
    try:
        mv = es_move(session, now)
    except Exception as ex:  # noqa: BLE001  (futures are optional; fall back to the base call)
        print('ES_FETCH_FAILED', ex, file=sys.stderr)
        mv = None
    head = [f"📊 SPX اليوم — {session.isoformat()}"]
    if mv:
        c = gap_call(spx, m, mv[0])
        up_o, dn_o = open_odds((c['anchor']-spx)/m)
        body = [bias_line(c, up_o, dn_o),
                f"الافتتاح المتوقع: {c['anchor']:,.0f} (تقدير من ES المتأخر، ليس سعر SPX فعليًا؛ فجوة {c['anchor']-spx:+,.0f} نقطة عن إغلاق أمس، ES {100*mv[0]:+.2f}%)",
                reach_line(c['levels']),
                invalidation_line(c['direction'], spx)]
        source_line = (f"البيانات: Yahoo يومي وES=F 5m متأخر/غير موثق (آخر شمعة "
                       f"{mv[1].astimezone(RIYADH).strftime('%H:%M')} الرياض، عمرها "
                       f"{max(0, int((now-(mv[1]+timedelta(minutes=5))).total_seconds()//60))} دقيقة)")
    else:
        lv = call_levels(spx, m)
        c = {'method': 'base', 'anchor': spx, 'direction': 'up', 'conf': UP_RATE,
             'levels': [{'k': None, 'high': lv['high'], 'low': lv['low'], 'p_high': HIT_HIGH, 'p_low': HIT_LOW}],
             'range': [lv['min_low'], lv['max_high']]}
        # Wording only (scored call/count unchanged): 54% is the unconditional base rate, not a call
        # for today. On 2026-12-31 it printed as "صاعد" while the (unfetched) futures gap said down.
        body = [f"الاتجاه: غير معروف — العقود الآجلة غير متاحة؛ {UP_RATE}% مجرد معدل تاريخي للصعود، ليست إشارة اليوم",
                f"النطاق من إغلاق أمس (تكرار تاريخي): قمة ≥ {lv['high']:,.0f} في {HIT_HIGH}% من الجلسات | "
                f"قاع ≤ {lv['low']:,.0f} في {HIT_LOW}% — قد يتحققان في الجلسة نفسها، فليستا بديلين.",
                f"بقاء القمة والقاع داخل {lv['min_low']:,.0f}–{lv['max_high']:,.0f}: {RANGE_RATE}% تاريخيًا",
                "إلغاء الانحياز: لا انحياز قابل للتنفيذ دون عقود آجلة؛ القرار للتنبيه فقط."]
        source_line = "البيانات: Yahoo يومي متأخر/غير موثق، والعقود الآجلة غير متاحة"
    if prev_fallback:
        source_line += "؛ إغلاق أمس من آخر شمعة 5 دقائق لفراغ صف Yahoo اليومي"
    c['trade'] = trade_plan(spx, m)
    gate = None
    try:   # automatic proof gate on live sessions (promotion.py); the message works without it
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import promotion as P
        gate = P.fetch(K_HIGH, K_LOW)
        c['gate'] = {'trade': gate['trade']['status'], 'direction': gate['direction']['status']}
    except Exception as e:  # noqa: BLE001
        print('GATE_FAILED', e, file=sys.stderr)
    if mv:
        try:
            c['explosion'] = ex = explosion_risk(session, c['anchor'])
            if ex['tier'] != 'normal':   # shown only on flagged days: the model is weak otherwise (AUC 0.62)
                body.append(f"⚡ خطر حركة قوية اليوم: {ex['label']} — حركة ≥ {ex['threshold_pts']:.0f} نقطة من الافتتاح "
                            f"تحدث في {ex['rate']}% من مثل هذه الأيام مقابل {ex['base_rate']}% عادة؛ الاتجاه غير معروف، ليست إشارة دخول")
        except Exception as e:  # noqa: BLE001  (risk line is optional)
            print('EXPLOSION_RISK_FAILED', e, file=sys.stderr)
    gx = gex_prev(session)
    if gx:
        c['gex'] = {'date': gx[0], 'value': gx[1], 'tier': gex_tier(gx[1])[0]}
    news = news_day(session)
    c['news'] = news
    body += gex_line(gx, m, news)
    body += news_line(news)
    body += plan_lines(c.get('explosion'), session,
                       gex_low=(bool(gx) and gex_tier(gx[1])[0] in ('neg', 'low')) or news == 'jobs')
    # Owner 2026-11-30: guidance only. Unproven candidates and the live record are kept for scoring (CALL_JSON, the
    # evening job and promotion.py) but shown only once the live gate marks a candidate PROVEN.
    st = lambda k: ((gate or {}).get(k) or {}).get('status')
    if st('trade') == 'PROVEN':
        body += trade_lines(c['trade'], gate)
    if st('reversal') == 'PROVEN':
        body += reversal_line(spx_rows, gate)
    gp = os.environ.get('GAMMA_JSON')
    if gp and os.path.isfile(gp):
        try:
            gm = json.loads(open(gp).read())
            c['gamma'] = {k: gm.get(k) for k in ('regime', 'flip', 'call_wall', 'put_wall', 'net_gamma_bn_per_1pct', 'spot', 'cboe_timestamp', 'levels')}
            # gamma radar is experimental: stored with the call, not shown (owner 2026-11-30)
        except Exception as e:  # noqa: BLE001  (radar is optional)
            print('GAMMA_LINE_FAILED', e, file=sys.stderr)
    c.update(session=session.isoformat(), prev_close=spx, prev_session=prev_session.isoformat(), m=m, vix=vix, sent_utc=now.isoformat(), source='Yahoo daily/ES=F 5m delayed/unverified')
    c.pop('label', None)
    print('CALL_JSON ' + json.dumps(c, ensure_ascii=False))
    lines = head + body + [
        "",
        f"إغلاق أمس {spx:,.2f} | VIX إغلاق أمس {vix:.1f} | الافتتاح {opening.astimezone(RIYADH).strftime('%H:%M')} الرياض"
        + (" ⚠️ وصل بعد الافتتاح" if late else ""),
        *calendar_notes(session),
        source_line + ("؛ GEX للجلسة السابقة من SqueezeMetrics" if gx else "")
        + f" | إغلاق الجلسة السابقة {prev_session.isoformat()}. النسب تكرارات تاريخية، لا احتمالات معايرة لليوم ولا توصية.",
    ]
    return "\n".join(lines)


def send(text, tries=4, sleep=time.sleep):
    """Deliver through the first channel that works: Telegram, then a GitHub issue, then email (notify_chain)."""
    if os.environ.get('TELEGRAM_NOTIFY', 'on').lower() == 'off':
        # Owner asked (2026-11-20) for no daily messages: compute and record silently. Turn on with repo variable
        # TELEGRAM_NOTIFY=on. The marker keeps the workflow's "done" and call-storage logic unchanged.
        print('TELEGRAM_OK_SILENT (TELEGRAM_NOTIFY=off, not sent)')
        return True
    if _telegram(text, tries, sleep):
        return True
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from notify_chain import fallback
    channel = fallback(text)
    if channel:
        # Same marker family as Telegram, so the workflows mark the day as delivered and do not resend.
        print(f'TELEGRAM_OK_FALLBACK (delivered via {channel})')
        return True
    return False


def _telegram(text, tries, sleep):
    token, chat = os.environ.get('TELEGRAM_BOT_TOKEN'), os.environ.get('TELEGRAM_CHAT_ID')
    if not token or not chat:
        print('NO_TELEGRAM_CREDENTIALS; message not sent')
        return False
    data = urllib.parse.urlencode({'chat_id': chat, 'text': text}).encode()
    # Telegram timed out from the GitHub runner on 2026-11-19: retry network errors and 5xx, never 4xx.
    for i in range(tries):
        try:
            resp = json.loads(urllib.request.urlopen(f'https://api.telegram.org/bot{token}/sendMessage', data=data, timeout=30).read())
            print('TELEGRAM_OK' if resp.get('ok') else f'TELEGRAM_FAILED {resp}')
            return bool(resp.get('ok'))
        except urllib.error.HTTPError as e:
            if e.code < 500:
                print(f'TELEGRAM_FAILED HTTP {e.code}')
                return False
            err = f'HTTP {e.code}'
        except OSError as e:
            err = f'{type(e).__name__}: {e}'
        print(f'TELEGRAM_RETRY {i+1}/{tries} {err}', file=sys.stderr, flush=True)
        if i < tries-1:
            sleep((10, 30, 60)[min(i, 2)])
    print('TELEGRAM_UNAVAILABLE')   # fallback channels are tried next; if all fail a later run retries
    return False


if __name__ == '__main__':
    force = '--force' in sys.argv
    try:
        msg = build(force=force)
    except DataUnavailable as e:
        print('DATA_UNAVAILABLE', e)   # not cached as sent: the next run retries; no failed-run email
        sys.exit(0)
    if msg is None:
        print('NO_SESSION_TODAY')
        sys.exit(0)
    if msg == 'LATE':
        print('LATE_AFTER_OPEN_NOT_SENT')
        sys.exit(0)
    print(msg)
    if '--dry-run' not in sys.argv:
        send(msg)   # TELEGRAM_OK is what the workflow records as sent; anything else is retried by a later run
