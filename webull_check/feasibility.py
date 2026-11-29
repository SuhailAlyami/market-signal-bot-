"""Webull OpenAPI feasibility check: market data only, never orders (only DataClient is imported).

Test A: SPY snapshot + latest 1-minute bars; reports how old the last bar is (data latency).
Test C: today's SPXW contracts near the money + live bid/ask snapshots (needs OPRA Non-Display entitlement).
Secrets: WEBULL_APP_KEY, WEBULL_APP_SECRET. Optional WEBULL_OPENAPI_TOKEN_DIR (2FA token reuse).
The first run with 2FA asks for approval in the Webull app within 5 minutes.
Written against webull-openapi-python-sdk 3.1.2 (MarketData.get_snapshot / get_batch_history_bar,
Instrument.get_option_contracts(root_symbol=...), OptionMarketData.get_option_snapshot)."""
import json
import os
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

NY = ZoneInfo('America/New_York')


def show(name, resp, limit=1500):
    code = getattr(resp, 'status_code', None)
    try:
        body = resp.json()
    except Exception:  # noqa: BLE001
        body = getattr(resp, 'text', str(resp))
    print(f'== {name}: HTTP {code}')
    print(json.dumps(body, ensure_ascii=False, default=str)[:limit])
    return code, body


def find(obj, *keys):
    """First value for any of keys, searching nested dicts/lists (field names are not assumed)."""
    if isinstance(obj, dict):
        for k in keys:
            if k in obj:
                return obj[k]
        obj = list(obj.values())
    if isinstance(obj, list):
        for x in obj:
            v = find(x, *keys)
            if v is not None:
                return v
    return None


def main():
    key, secret = os.environ.get('WEBULL_APP_KEY'), os.environ.get('WEBULL_APP_SECRET')
    if not key or not secret:
        print('MISSING_SECRETS: add WEBULL_APP_KEY and WEBULL_APP_SECRET in GitHub Secrets'); return 1
    from webull.core.client import ApiClient
    from webull.data.data_client import DataClient
    from webull.data.common.category import Category
    from webull.data.common.timespan import Timespan
    api = ApiClient(key, secret, 'us')
    api.add_endpoint('us', 'api.webull.com')
    if os.environ.get('WEBULL_OPENAPI_TOKEN_DIR'):
        api.set_token_dir(os.environ['WEBULL_OPENAPI_TOKEN_DIR'])
    data = DataClient(api)
    now = datetime.now(timezone.utc)
    print('run at', now.isoformat(), '| NY', now.astimezone(NY).strftime('%Y-%m-%d %H:%M:%S'))

    # Test A: SPY
    _, snap = show('A1 SPY snapshot', data.market_data.get_snapshot('SPY', Category.US_ETF.name))
    _, bars = show('A2 SPY 1m bars', data.market_data.get_batch_history_bar(['SPY'], Category.US_ETF.name, Timespan.M1.name, '5'))
    t = find(bars, 'time', 'timestamp', 'trade_time')
    if t is not None:
        try:
            ts = datetime.fromtimestamp(int(t)/1000, timezone.utc) if str(t).isdigit() else datetime.fromisoformat(str(t).replace('Z', '+00:00'))
            print(f'A3 last 1m bar {ts.isoformat()} | age {(now - ts).total_seconds():.0f} s')
        except Exception as e:  # noqa: BLE001
            print('A3 could not parse bar time', t, e)
    spy = find(snap, 'price', 'close', 'last_price')

    # Test C: SPXW contracts expiring today (or next session) around the money
    today = now.astimezone(NY).date().isoformat()
    centre = float(spy) * 10 if spy else None   # SPX is about 10x SPY: only to pick a strike window
    kw = dict(underlying_symbols='SPX', root_symbol='SPXW', start_date=today, page_size=200)
    if centre:
        kw.update(strike_price_gte=round(centre - 60), strike_price_lte=round(centre + 60))
    _, contracts = show('C1 SPXW contracts today', data.instrument.get_option_contracts(**kw), 3000)
    syms = []
    def collect(o):
        if isinstance(o, dict):
            s = o.get('symbol') or o.get('option_symbol')
            if s and 'SPXW' in str(s):
                syms.append(s)
            for v in o.values(): collect(v)
        elif isinstance(o, list):
            for v in o: collect(v)
    collect(contracts)
    syms = sorted(set(syms))[:20]
    print('C2 contracts found', len(syms), syms[:6])
    if syms:
        show('C3 SPXW snapshots (bid/ask)', data.option_market_data.get_option_snapshot(','.join(syms), Category.US_OPTION.name), 4000)
    print('DONE (no orders were placed: only market-data endpoints were called)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
