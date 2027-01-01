"""Month-end last-10-minutes alert (owner request 2026-11-29).

Rule (research/monthend_20261128, last10dir.py): on the last NYSE session of a month, the 15:50 -> 16:00 NY move went
AGAINST the month-to-date move (month's first open -> 15:50) on 17 of 22 month-ends in 2025-26 (+6.8 pts average,
pension/portfolio rebalancing). Small sample: not proven.

One job per month-end: started early by several GitHub cron slots, it waits until ~15:48:30 NY, reads the live ^GSPC
1-minute price, and sends one Telegram message. Fails closed (no message) on stale or missing data, on a non month-end
session, on an early-close session, or when started after 15:48:30 (dedupe: queued later jobs).
"""
import sys
import time
from datetime import datetime, timedelta, timezone

import daily_range as D

import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from spx_spot import fetch_spot  # noqa: E402

# How far price went in the called direction within 15:50-16:00 (max favorable excursion), 21 month-ends 2025-26
# (research/monthend_20261128/last10_targets.py): +5 pts 86%, +10 pts 57%, +20 pts 24%. Against first: median 4.5 pts.
TARGETS = ((5, 86), (10, 57), (20, 24))
MAX_WAIT = 300              # minutes one job may wait; a GitHub job is capped at 6 h, so longer waits are relayed
SEND_AT = 15*60 + 48.5      # minutes after midnight NY: leaves about 10 minutes to act before the 16:00 close
MAX_STALE = timedelta(minutes=2)  # from completed 1m bar END; Yahoo delay is unverified


def is_month_end(session):
    s = session.isoformat()
    return D.CAL.is_session(s) and D.CAL.next_session(s).month != session.month


def decide(month_open, price):
    """Direction for the last 10 minutes: against the month-to-date move."""
    mtd = price/month_open - 1
    return ('up' if mtd < 0 else 'down'), mtd


def month_open(session):
    r = D.yahoo_chart('^GSPC', 'interval=1d&range=2mo')
    q = r['indicators']['quote'][0]
    for t, o in zip(r['timestamp'], q['open']):
        d = datetime.fromtimestamp(t, timezone.utc).astimezone(D.NY).date()
        if o and d.year == session.year and d.month == session.month:
            return d, o
    raise D.DataUnavailable('no session of this month in Yahoo daily data')


def live_price(now, spot_fetcher=None):
    """Decision price from the fast ^GSPC spot quote (measured ~1s old in
    session), not a completed 1m bar. Fail closed: a stale (>120s),
    rate-limited or malformed reading raises DataUnavailable, no retry."""
    spot = (spot_fetcher or fetch_spot)()
    if not spot.get('usable'):
        raise D.DataUnavailable(f"fast spot unusable: {spot.get('status')} "
                                f"age={spot.get('age_seconds')} http={spot.get('http_status')}")
    t = datetime.fromtimestamp(spot['market_time'], timezone.utc)
    if t > now + timedelta(seconds=5):
        raise D.DataUnavailable('fast spot timestamp in the future')
    return t, spot['price']


def message(session, first_day, m_open, t, price, direction, mtd, now=None):
    arrow = 'صعود 📈 (CALL)' if direction == 'up' else 'هبوط 📉 (PUT)'
    month_dir = 'نازل' if mtd < 0 else 'صاعد'
    s = 1 if direction == 'up' else -1
    age_text = 'غير متاح' if now is None else f"{max(0, int((now-t).total_seconds()))} ثانية"
    return "\n".join([
        f"🗓️ الإغلاق الشهري — آخر 10 دقائق ({session.isoformat()})",
        f"الشهر {month_dir} {100*mtd:+.2f}% (افتتاح {first_day.isoformat()} {m_open:,.0f} ← الآن {price:,.0f})",
        f"الانحياز حتى الإغلاق: {arrow}، عكس اتجاه الشهر (إعادة توازن المحافظ) — انحياز تاريخي، لا إشارة مؤكدة.",
        "الأهداف من السعر الحالي (تكرار الوصول قبل الإغلاق في العينة):",
        *[f"  {i}) {price + s*k:,.0f} ({'+' if s > 0 else '−'}{k} نقطة): {pct}%" for i, (k, pct) in enumerate(TARGETS, 1)],
        "تنبيه توقيت: نسب الأهداف والسجل مقاسة تاريخيًا من سعر 15:50 نيويورك، وقراءتنا 15:48 تقريبًا؛ "
        "قد ينعكس ضدك أولًا حتى ~15 نقطة (عادة 4–5) قبل أن يتجه، فالأهداف ليست أهداف عقد.",
        "السجل: صحّ في 17 من 22 إغلاقًا شهريًا (2025–2026)، بمتوسط حوالي 7 نقاط. عيّنة صغيرة، ليست ضمانًا.",
        "لا مستوى إلغاء مقاسًا في هذه الرسالة؛ لا دخول منها وحدها.",
        f"المصدر: Yahoo ^GSPC spot سريع (غير موثّق) | قراءة {t.astimezone(D.RIYADH).strftime('%H:%M:%S')} الرياض | عمرها عند الإرسال {age_text} | تحقق من سعر الوسيط؛ ليست أمر دخول.",
    ])


def relay():
    """Start a fresh run of this workflow (workflow_dispatch runs start promptly, unlike late cron runs)."""
    import json
    import os
    import urllib.request
    repo, token = os.environ.get('GITHUB_REPOSITORY'), os.environ.get('GITHUB_TOKEN')
    if not repo or not token:
        print('RELAY_SKIPPED (no GITHUB_TOKEN)'); return False
    req = urllib.request.Request(f'https://api.github.com/repos/{repo}/actions/workflows/month_end_last10.yml/dispatches',
                                 data=json.dumps({'ref': 'main'}).encode(), method='POST',
                                 headers={'Authorization': f'Bearer {token}', 'Accept': 'application/vnd.github+json'})
    urllib.request.urlopen(req, timeout=30)
    print('RELAYED'); return True


def run(now_fn=lambda: datetime.now(timezone.utc), sleep=time.sleep, send=None,
        get_open=month_open, get_price=live_price, relay_fn=relay):
    send = send or D.send
    now = now_fn(); x = now.astimezone(D.NY); session = x.date()
    if not is_month_end(session):
        print('NOT_MONTH_END', session); return 0
    if D.CAL.session_close(session.isoformat()).to_pydatetime().astimezone(D.NY).hour != 16:
        print('EARLY_CLOSE_SKIPPED', session); return 0
    mins = x.hour*60 + x.minute + x.second/60
    if mins > SEND_AT:
        # A job queued behind the one that already sent starts after SEND_AT: exit, so the alert is sent only once.
        print('TOO_LATE', x.strftime('%H:%M:%S')); return 0
    if SEND_AT - mins > MAX_WAIT:
        sleep(MAX_WAIT*60)          # an early start: wait the most one job can, then hand over to a fresh run
        relay_fn()
        return 0
    first_day, m_open = get_open(session)
    if mins < SEND_AT:
        sleep((SEND_AT - mins)*60)
    now = now_fn()
    try:
        t, price = get_price(now)
    except D.DataUnavailable as e:
        print('DATA_UNAVAILABLE_NOT_SENT', e); return 0
    direction, mtd = decide(m_open, price)
    text = message(session, first_day, m_open, t, price, direction, mtd, now=now)
    print(text)
    send(text)
    return 1


if __name__ == '__main__':
    sys.exit(0 if run() >= 0 else 1)
