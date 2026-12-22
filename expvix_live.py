"""Live EXPVIX explosion alert (owner request 2026-12-07: adopt the candidate and alert on it).
EXPERIMENTAL, NOT PROVEN: research/explosion_detect_20261206 (2025 / 2026 positive, 2026 weak, modelled option prices);
the forward shadow test keeps judging it (PROMOTE/DROP at 30 signals). No orders, no option quotes or strikes.
Rule (same as research/forward_shadow/rules.py expvix): SPX 5m bar closing 10:00-15:00 NY beyond the high/low of the
previous 12 bars, with range >= 2x their mean range, while the VIX 5m bar of the same minutes moved against the break.
Data: Yahoo ^GSPC and ^VIX 5m bars (public feed, may be delayed; bar time and age are in the message).
Runs inside the breakout-live GitHub job loop (render_breakout.run_session), once a minute; each signal sent once,
at most MAX_PER_DAY a day, only while its completed bar is <= 2 min old. Yahoo delay is unverified, so older bars fail closed. Stdlib only."""
import json
import os
import urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from operational_gate import DailyNotificationGate
from spx_spot import spot_line

NY, RIYADH = ZoneInfo('America/New_York'), ZoneInfo('Asia/Riyadh')
MAX_PER_DAY = int(os.getenv('EXPVIX_MAX_PER_DAY', '3'))
MAX_SIGNAL_AGE = timedelta(minutes=2)
SOURCE = 'Yahoo ^GSPC/^VIX 5m (delayed/unverified)'


def fetch_5m(symbol, now):
    """Completed 5m bars of today's regular session: {minute_of_day_NY: (t_utc, o, h, l, c)}."""
    last = None
    for host in ('query1.finance.yahoo.com', 'query2.finance.yahoo.com'):
        try:
            req = urllib.request.Request(f'https://{host}/v8/finance/chart/{urllib.request.quote(symbol)}?interval=5m&range=1d',
                                         headers={'User-Agent': 'Mozilla/5.0 (suhail-hunter expvix)'})
            r = json.loads(urllib.request.urlopen(req, timeout=15).read())['chart']['result'][0]
            q = r['indicators']['quote'][0]; out = {}
            for i, ts in enumerate(r.get('timestamp') or []):
                v = (q['open'][i], q['high'][i], q['low'][i], q['close'][i])
                if None in v:
                    continue
                t = datetime.fromtimestamp(ts, timezone.utc); x = t.astimezone(NY); k = x.hour*60+x.minute
                if t+timedelta(minutes=5) <= now and 570 <= k < 960 and x.date() == now.astimezone(NY).date():
                    out[k] = (t, *v)
            return out
        except Exception as e:  # noqa: BLE001
            last = e
    raise RuntimeError(f'Yahoo {symbol} unavailable: {last}')


def signals(spx, vix):
    """spx / vix: {minute: (t, o, h, l, c)} 5m bars. Returns [{t, minute, side, close, invalid}]."""
    ks = sorted(spx); out = []
    for i in range(12, len(ks)):
        k = ks[i]
        if not 600 <= k <= 900:
            continue
        if ks[i-12:i] != list(range(k-60, k, 5)):
            continue  # previous hour must be a consecutive 5m grid
        _, o, h, l, c = spx[k]; prev = [spx[j] for j in ks[i-12:i]]
        hi = max(b[2] for b in prev); lo = min(b[3] for b in prev)
        d = 1 if c > hi else -1 if c < lo else 0
        vb = vix.get(k)
        if not d or (h-l) < 2*sum(b[2]-b[3] for b in prev)/12 or not vb or d*(vb[4]-vb[1]) >= 0:
            continue
        out.append(dict(t=spx[k][0], minute=k, side=d, close=c, invalid=(l if d > 0 else h),
                        vix_from=vb[1], vix_to=vb[4]))
    return out


def message(s, now, spot=None):
    x = s['t'].astimezone(NY); end = x+timedelta(minutes=35)
    age = max(0, int((now-(s['t']+timedelta(minutes=5))).total_seconds()))
    side = 'صعود ⬆️ (فكرة CALL)' if s['side'] > 0 else 'هبوط ⬇️ (فكرة PUT)'
    return '\n'.join([
        f'⚡ إنذار انفجار EXPVIX — {side}',
        f"SPX أغلق {s['close']:.2f} شمعة 5د {x:%H:%M} نيويورك (عمر الشمعة {age} ثانية؛ المصدر: {SOURCE})",
        *([spot_line(spot)] if spot_line(spot) else []),
        f"تسارع + كسر أعلى/أدنى ساعة، وVIX عكسه ({s['vix_from']:.2f} → {s['vix_to']:.2f})",
        f"إلغاء الفكرة: عودة SPX {'تحت' if s['side'] > 0 else 'فوق'} {s['invalid']:.2f} | تنتهي {end:%H:%M} نيويورك = {end.astimezone(RIYADH):%H:%M} الرياض (30 دقيقة بعد الشمعة)",
        'تجريبي غير مثبت (الحكم عند 30 إشارة في الاختبار الأمامي). رصد فقط وليس دخولًا تنفيذيًا؛ تحقق من الوسيط. لا أسعار خيارات ولا أوامر.',
    ])


def check(now, state, send, fetch=fetch_5m, gate=None, spot_fetcher=None):
    """One pass: send only signals whose completed bar is <= MAX_SIGNAL_AGE old."""
    x = now.astimezone(NY); day = x.date().isoformat()
    if not 600 <= x.hour*60+x.minute <= 15*60+10:
        return 0
    gate = gate or DailyNotificationGate.from_env(os.path.dirname(state.path) or '.')
    n = 0
    spot, spot_tried = None, False
    for s in signals(fetch('^GSPC', now), fetch('^VIX', now)):
        key = 'expvix-'+s['t'].isoformat()
        age = now-(s['t']+timedelta(minutes=5))
        if key in state.sent(day) or not timedelta(0) <= age <= MAX_SIGNAL_AGE:
            continue
        if sum(k.startswith('expvix-') for k in state.sent(day)) >= MAX_PER_DAY:
            break
        if spot_fetcher is not None and not spot_tried:
            spot_tried = True  # one spot request per pass, only when an alert will send; never retried on 429
            try:
                spot = spot_fetcher()
            except Exception:  # noqa: BLE001  (context line only; stale/failed spot is omitted)
                spot = None
        allowed, _ = gate.reserve(key=key, channel='telegram', state='TRIGGER',
                                  symbol='SPX', direction='UP' if s['side'] > 0 else 'DOWN', now=now)
        if not allowed:
            continue
        # Reserve in the rule state too, before network: uncertain delivery
        # must not be resent by the next minute's loop.
        if not state.reserve(day, key):
            continue
        if send(message(s, now, spot)):
            n += 1
    return n
