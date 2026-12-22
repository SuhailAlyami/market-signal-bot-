"""Live OR30 sweep + CISD reversal on SPX (^GSPC 5m), one Telegram alert a day at most.

Rule (frozen 2026-12-03, research in research/or30_sweep_20261203/README.md):
  1. Opening range = high/low of the six 5m bars 09:30-09:55 NY.
  2. Filter: range width >= 0.412 % of the first bar's open (wide open). Otherwise no trade that day.
  3. From 10:00 to 11:30 NY, the FIRST completed 5m bar that closes back inside the range after price traded beyond
     it decides the day:
       above the high, close back below the high -> PUT ; below the low, close back above the low -> CALL.
  4. CISD: the close must also be beyond the open of the last opposite candle (last bullish open for a PUT,
     last bearish open for a CALL) since 10:00. If not, no trade that day.
  5. Entry = that close, stop = extreme of the sweep (risk >= 1 point), target = 2 x risk, exit by the close.
Research (net of 0.5 pt): 2005-2012 +0.07 R (n=247), 2013-2020 +0.05 R (n=126), Aug-Dec 2026 +1.23 R (n=4).
Every confidence interval includes 0: not proven. Stdlib + range_alert helpers only.
"""
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

NY, RIYADH = ZoneInfo('America/New_York'), ZoneInfo('Asia/Riyadh')
MIN_WIDTH_PCT = 0.412
MIN_RISK = 1.0
TARGET_R = 2.0
MAX_SIGNAL_AGE = timedelta(minutes=2)
SOURCE = 'Yahoo ^GSPC 5m (delayed/unverified)'
HERE = os.path.dirname(os.path.abspath(__file__))
from operational_gate import DailyNotificationGate
from spx_spot import fetch_spot, spot_line


def fetch_gspc_5m(now):
    """Completed ^GSPC 5m bars of today's regular session: [(t_utc, o, h, l, c)]."""
    sys.path.insert(0, os.path.join(HERE, 'range_alert'))
    from daily_range import yahoo_chart
    r = yahoo_chart('^GSPC', 'interval=5m&range=1d')
    q = r['indicators']['quote'][0]
    out = []
    for i, ts in enumerate(r['timestamp']):
        v = [q['open'][i], q['high'][i], q['low'][i], q['close'][i]]
        if None in v:
            continue
        t = datetime.fromtimestamp(ts, timezone.utc)
        x = t.astimezone(NY)
        if t + timedelta(minutes=5) <= now and 570 <= x.hour*60+x.minute < 960:
            out.append((t, *v))
    return out


def signal(B):
    """B: one session's completed 5m bars in time order. Returns the day's trade dict, or None (decided/no trade),
    or 'wait' when the day is not decided yet."""
    mins = lambda b: (lambda x: x.hour*60+x.minute)(b[0].astimezone(NY))
    opening = [b for b in B if 570 <= mins(b) < 600]
    if len(opening) < 6:
        return 'wait' if not B or mins(B[-1]) < 600 else None
    if [mins(b) for b in opening] != list(range(570, 600, 5)):
        return None  # opening range must be the exact consecutive grid
    hi, lo = max(b[2] for b in opening), min(b[3] for b in opening)
    if (hi-lo)/opening[0][1]*100 < MIN_WIDTH_PCT:
        return None
    run_hi, run_lo, last_bull, last_bear = float('-inf'), float('inf'), None, None
    expected = 600
    for b in B:
        m = mins(b)
        if m < 600:
            continue
        if m != expected:
            return None  # a missing sweep bar can hide the deciding close
        expected += 5
        if m > 690:
            return None
        t, o, h, l, c = b
        run_hi, run_lo = max(run_hi, h), min(run_lo, l)
        d = -1 if (run_hi > hi and c < hi) else 1 if (run_lo < lo and c > lo) else 0
        if d:
            cisd = (last_bull is not None and c < last_bull) if d < 0 else (last_bear is not None and c > last_bear)
            stop = run_hi if d < 0 else run_lo
            risk = abs(c-stop)
            if not cisd or risk < MIN_RISK:
                return None
            return dict(t=t, d=d, e=c, stop=stop, tgt=c+d*TARGET_R*risk, risk=risk, hi=hi, lo=lo)
        if c > o:
            last_bull = o
        elif c < o:
            last_bear = o
    return 'wait'


def message(x, now=None, spot=None):
    rt = lambda t: t.astimezone(RIYADH).strftime('%H:%M')
    age_text = 'غير متاح' if now is None else f"{max(0, int((now-(x['t']+timedelta(minutes=5))).total_seconds()))} ثانية"
    side = 'CALL 📈' if x['d'] > 0 else 'PUT 📉'
    return '\n'.join([
        f"🎯 مسح نطاق أول 30 دقيقة + CISD (تغيّر حالة التسليم) — {side}",
        f"SPX: إغلاق الإشارة {x['e']:,.2f} | إلغاء مرجعي {x['stop']:,.2f} | هدف مرجعي {x['tgt']:,.2f} (2R)",
        *([spot_line(spot)] if spot_line(spot) else []),
        f"النطاق {x['lo']:,.2f}–{x['hi']:,.2f} | شمعة {rt(x['t'])}–{rt(x['t']+timedelta(minutes=5))} الرياض | أفق الفكرة حتى إغلاق اليوم، لا أمر خروج",
        f"المصدر: {SOURCE} | عمر الشمعة عند الرصد: {age_text} | تحقق من سعر الوسيط قبل أي قرار.",
        "تجريبي غير مثبت إحصائيًا؛ رصد فقط وليس أمر دخول.",
    ])


def run_session(send=None, now_fn=lambda: datetime.now(timezone.utc), sleep=time.sleep, fetch=fetch_gspc_5m, gate=None, state=None, spot_fetcher=None):
    """GitHub Actions job: checks every 60 s from 10:00 until the day is decided or 11:40 NY. One alert at most."""
    if send is None:
        sys.path.insert(0, os.path.join(HERE, 'range_alert'))
        from daily_range import CAL, send as tg_send
        if not CAL.is_session(now_fn().astimezone(NY).strftime('%Y-%m-%d')):
            print('NO_SESSION_TODAY'); return 0
        send = tg_send
    x = now_fn().astimezone(NY)
    if not (9*60+30 <= x.hour*60+x.minute <= 11*60+35):
        print('OUTSIDE_WINDOW', x.strftime('%H:%M')); return 0
    print('OR30_LIVE_START', x.isoformat())
    while True:
        now = now_fn()
        m = now.astimezone(NY)
        if m.hour*60+m.minute > 11*60+40:
            print('OR30_NO_TRADE'); return 0
        try:
            B = [b for b in fetch(now) if b[0].astimezone(NY).date() == m.date()]
            s = signal(B)
        except Exception as e:  # noqa: BLE001  (data problems are logged only, never sent)
            print('CHECK_FAILED', e); s = 'wait'
        if s is None:
            print('OR30_NO_TRADE'); return 0
        if s != 'wait':
            age = now - (s['t']+timedelta(minutes=5))
            if not timedelta(0) <= age <= MAX_SIGNAL_AGE:
                print('OR30_STALE_NOT_SENT', s['t'].isoformat()); return 0
            state_dir = os.getenv('HUNTER_STATE_DIR', '.hunter-state')
            gate = gate or DailyNotificationGate.from_env(state_dir)
            if state is None:
                from render_breakout import State
                state = State(os.path.join(state_dir, 'or30_sent.json'))
            key = 'or30-' + s['t'].isoformat()
            allowed, _ = gate.reserve(key=key, channel='telegram', state='TRIGGER',
                                      symbol='SPX', direction='UP' if s['d'] > 0 else 'DOWN', now=now)
            if not allowed or not state.reserve(now.astimezone(NY).date().isoformat(), key, 1):
                print('OR30_DEDUPLICATED_OR_CAPPED', s['t'].isoformat()); return 0
            spot = None
            fetcher = spot_fetcher if spot_fetcher is not None else (fetch_spot if fetch is fetch_gspc_5m else None)
            if fetcher is not None:  # one request; stale/429 spot is omitted, never retried
                try:
                    spot = fetcher()
                except Exception:  # noqa: BLE001  (context line only)
                    spot = None
            ok = send(message(s, now, spot))
            print('OR30_SENT' if ok else 'OR30_SEND_FAILED', json.dumps({k: (v.isoformat() if k == 't' else v) for k, v in s.items()}))
            return 1 if ok else 0
        from poll_schedule import seconds_until_boundary
        sleep(seconds_until_boundary(now_fn(), 60))


if __name__ == '__main__':
    run_session()
