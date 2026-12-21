"""Strict ES recommendation gate. Experimental/incomplete events never publish."""
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import urllib.request
from zoneinfo import ZoneInfo
from operational_gate import DailyNotificationGate, ScenarioDeliveryLedger, load_readiness_evidence


def recommendation(event, heartbeat, now):
    """Return a fully specified ES issue or a concrete blocking reason."""
    def age(value):
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None: raise ValueError('naive timestamp')
        return (now-parsed).total_seconds()
    try:
        gate = heartbeat.get('readiness_gate') or load_readiness_evidence(now=now)
        if not gate.get('executable_alerts_allowed'):
            return None, 'readiness_not_proven_shadow_only'
        if heartbeat.get('status') != 'ok': return None, 'unhealthy_feed'
        if event.get('signal_status') != 'COMPLETE' or event.get('notify_eligible') is not True:
            return None, 'conditions_not_complete'
        if event.get('state') != 'TRIGGER' or event.get('symbol') not in ('ES','ES=F','SPX'):
            return None, 'not_confirmed_es'
        symbol='SPX' if event['symbol']=='SPX' else 'ES'
        status = heartbeat['symbols'][event['symbol']]
        metadata = status['feed_metadata']
        if (status['status'] != 'ok' or metadata.get('source') != 'IBKR Gateway TWS API'
                or metadata.get('market_data_type') != 1 or not status.get('live_feed_verified')):
            return None, 'realtime_unverified'
        if not all(0 <= age(t) <= limit for t,limit in (
                (heartbeat['timestamp'],30),(metadata['last_trade_time'],10 if symbol=='SPX' else 60),
                (event['detected_at'],60),(event['bar_end'],90))):
            return None, 'stale_or_future_data'
        current = float(metadata['last_price'])
        zone = [float(x) for x in event['entry_zone']]
        targets = [float(x) for x in event['targets']]
        stop = float(event['stop_loss'])
        if len(zone)!=2 or len(targets)<2 or not all(math.isfinite(x) and x>0 for x in zone+targets+[stop]):
            return None, 'invalid_levels'
        direction = event['direction']
        valid = (stop < zone[0] <= zone[1] < targets[0] < targets[1] if direction=='UP' else
                 targets[1] < targets[0] < zone[0] <= zone[1] < stop if direction=='DOWN' else False)
        if not valid or not str(event['reason']).strip() or not str(event['event_id']).strip():
            return None, 'inconsistent_or_missing_conditions'
        if not math.isfinite(current) or not zone[0] <= current <= zone[1]:
            return None, 'price_outside_entry_zone'
        contract_text=''
        if symbol=='SPX':
            option=event['option_contract']
            bid,ask=float(option['bid']),float(option['ask'])
            if (option['symbol']!='SPX' or option['market_data_type']!=1 or not option['live_verified']
                or option['right']!=('C' if direction=='UP' else 'P') or int(option['contract_id'])<=0
                or option['expiry']!=now.astimezone(ZoneInfo('America/New_York')).date().isoformat()
                or not 0<=age(option['quote_time'])<=10 or not 0<bid<=ask
                or option.get('size_status')!='provided'
                or not isinstance(option.get('bid_size'),(int,float)) or isinstance(option.get('bid_size'),bool)
                or not isinstance(option.get('ask_size'),(int,float)) or isinstance(option.get('ask_size'),bool)
                or float(option['bid_size'])<0 or float(option['ask_size'])<0
                or not str(option.get('source','')).strip()
                or option.get('quote_timestamp_kind') not in ('provider_bid_ask','local_receipt_not_exchange_timestamp')
                or not all(math.isfinite(x) for x in (bid,ask,float(option['strike'])))
                or abs(float(option['strike'])/current-1)>.01 or ask-bid>.75 or (ask-bid)/((ask+bid)/2)>.10):
                return None,'spx_option_unverified_or_stale'
            contract_text=(f"العقد المرصود: SPX {option['expiry']} {option['right']} {option['strike']}\n"
                f"Bid: {bid} ({option['bid_size']}) | Ask: {ask} ({option['ask_size']}) | ConId: {option['contract_id']}\n"
                f"وقت استلام عرض العقد: {option['quote_time']} | المصدر: {option['source']}\n"
                'مستويات الدخول والوقف والأهداف أعلاه تخص مؤشر SPX؛ ليست أسعار خروج لعقد الخيار.\n')
        identity='|'.join((symbol,direction,event['bar_end'],event.get('rule_version','v1')))
        key = hashlib.sha256(identity.encode()).hexdigest()[:24]
        return {'key':key,'title':f"[Suhail {symbol} {key}] {'UP' if direction=='UP' else 'DOWN'}",
            'body': ('تنبيه اختراق مؤكد بقواعد محددة؛ الأداء خارج العينة غير مثبت.\n' +
                ('الأصل: SPX | تأكيد مساعد من ES، دون تحويل أسعاره\n' if symbol=='SPX' else 'الأصل: ES (عقد مستقبلي؛ ليست توصية على خيارات SPX)\n') +
                f"الاتجاه: {'صاعد 📈' if direction=='UP' else 'هابط 📉'} | السعر عند الرصد: {current:,.2f}\nسبب الإشارة: {event['reason']}\n"
                f"منطقة الدخول: {zone[0]:,.2f}–{zone[1]:,.2f}\nإلغاء/وقف الخسارة: {stop:,.2f}\n"
                f"الهدف 1: {targets[0]:,.2f} | الهدف 2: {targets[1]:,.2f}\n"
                f"وقت الرصد: {datetime.fromisoformat(event['detected_at']).astimezone(ZoneInfo('Asia/Riyadh')).strftime('%H:%M:%S')} الرياض "
                f"(عمر الشمعة {age(event['bar_end']):.0f} ثانية)\n"
                f"البيانات: {metadata['source']} — لحظية موثقة، آخر صفقة قبل {age(metadata['last_trade_time']):.0f} ثانية\n" +
                contract_text+'تنبيه فقط؛ لا تنفيذ صفقات.\n'
                f"<!-- suhail-event:{key} -->")}, None
    except (KeyError, TypeError, ValueError, OverflowError):
        return None, 'incomplete_conditions'


def exit_message(event, heartbeat, now):
    """Scenario-linked exit; readiness/cap never suppress a delivered trigger's exit."""
    try:
        if event.get('state') not in ('EXIT','INVALIDATION'):
            return None, 'not_exit_event'
        if not event.get('scenario_id') or not event.get('event_id'):
            return None, 'exit_scenario_unlinked'
        detected = datetime.fromisoformat(event['detected_at'])
        if detected.tzinfo is None or not -5 <= (now-detected).total_seconds() <= 300:
            return None, 'stale_or_future_exit'
        symbol = 'SPX' if event.get('symbol') == 'SPX' else 'ES'
        identity = f"exit|{event['scenario_id']}|{event['state']}"
        key = hashlib.sha256(identity.encode()).hexdigest()[:24]
        price = event.get('price')
        price_text = 'غير متاح (لا سعر مختلق)' if price is None else str(price)
        state_ar = 'خروج' if event['state'] == 'EXIT' else 'إلغاء'
        dir_ar = {'UP': 'صاعد 📈', 'DOWN': 'هابط 📉'}.get(event.get('direction'), event.get('direction'))
        body = (f"{state_ar} مرتبط بالسيناريو {event['scenario_id']}\n"
                f"الأصل: {symbol} | الاتجاه: {dir_ar}\n"
                f"السبب: {event.get('reason')}\n"
                f"السعر المرجعي: {price_text} | مستوى الإلغاء: {event.get('invalidation')}\n"
                f"وقت الرصد: {detected.astimezone(ZoneInfo('Asia/Riyadh')).strftime('%H:%M:%S')} الرياض "
                f"(قبل {(now-detected).total_seconds():.0f} ثانية)\n"
                "تنبيه خروج فقط؛ لا تنفيذ صفقات تلقائي.\n"
                f"<!-- suhail-exit:{key} -->")
        return {'key': key, 'title': f"[Suhail {symbol} EXIT {key}] {event['state']}",
                'body': body, 'scenario_id': event['scenario_id'], 'state': event['state']}, None
    except (KeyError, TypeError, ValueError, OverflowError):
        return None, 'incomplete_exit_event'


def deliver(events, heartbeat, directory, now=None, gate=None, ledger=None):
    fixed_clock=now is not None
    now = now or datetime.now(timezone.utc)
    base_directory = Path(directory)
    directory = base_directory/'github-delivery'; directory.mkdir(parents=True,exist_ok=True)
    gate = gate or DailyNotificationGate.from_env(base_directory)
    ledger = ledger or ScenarioDeliveryLedger.from_directory(base_directory)
    results = []
    for event in events:
        is_exit = event.get('state') in ('EXIT','INVALIDATION')
        if is_exit and not ledger.has(event.get('scenario_id'), channel='github'):
            results.append({'event_id':event.get('event_id'),'status':'blocked','reason':'trigger_not_delivered_on_channel'})
            continue
        message, reason = (exit_message(event, heartbeat, now) if is_exit
                           else recommendation(event, heartbeat, now))
        if not message:
            results.append({'event_id':event.get('event_id'),'status':'blocked','reason':reason})
            continue
        receipt = directory/(message['key']+'.json')
        if receipt.exists():
            try:
                prior = json.loads(receipt.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                prior = {}
            if prior.get('status') == 'github_accepted':
                ledger.mark(event.get('scenario_id'), channel='github',
                            kind=event.get('state') if is_exit else 'TRIGGER')
            results.append({'status':'deduplicated','key':message['key']}); continue
        allowed, gate_reason = gate.reserve_event(
            {**event, 'key': message['key']}, channel='github', now=now)
        if not allowed:
            results.append({'event_id':event.get('event_id'),'status':'blocked','reason':gate_reason})
            continue
        token = os.getenv('GITHUB_TOKEN','')
        repo = os.getenv('HUNTER_GITHUB_REPOSITORY','SuhailAlyami/market-signal-bot-')
        try:
            gh = Path(os.environ['HUNTER_GH_EXECUTABLE']) if os.getenv('HUNTER_GH_EXECUTABLE') else Path.home()/'.local/share/suhail-hunter/gh/gh.exe'
        except RuntimeError:
            gh = Path('/nonexistent-gh')
        cli = False
        if not token and gh.is_file():
            try:
                cli = subprocess.run([str(gh),'auth','status','--hostname','github.com'],
                        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5).returncode==0
            except (OSError,subprocess.TimeoutExpired):
                pass
        if not token and not cli:
            results.append({'status':'github_auth_unavailable','key':message['key']}); continue
        if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repo):
            raise ValueError('Invalid repository')
        # Authentication can take time: recheck immediately before reserving/sending.
        if not fixed_clock and not is_exit:
            message,reason=recommendation(event,heartbeat,datetime.now(timezone.utc))
            if message is None:
                results.append({'status':'blocked','reason':reason});continue
        # Durable reservation before network: uncertain outcomes never auto-resend.
        with receipt.open('x',encoding='utf-8') as stream:
            json.dump({'status':'reserved','time':now.isoformat(),'key':message['key']},stream)
        try:
            if cli:
                body_path = directory/(message['key']+'.md')
                body_path.write_text(message['body'],encoding='utf-8')
                try:
                    result = subprocess.run([str(gh),'issue','create','--repo',repo,
                        '--title',message['title'],'--body-file',str(body_path)],
                        capture_output=True,text=True,timeout=20)
                    if result.returncode: raise RuntimeError('github_cli_delivery_failed')
                    url=result.stdout.strip()
                    if not re.fullmatch(r'https://github.com/'+re.escape(repo)+r'/issues/[0-9]+',url):
                        raise ValueError('github_receipt_unverified')
                    status={'status':'github_accepted','issue_number':int(url.rsplit('/',1)[-1]),'url':url}
                finally:
                    body_path.unlink(missing_ok=True)
                temporary=receipt.with_suffix('.tmp');temporary.write_text(json.dumps(status),encoding='utf-8');temporary.replace(receipt);ledger.mark(event.get('scenario_id'),channel='github',kind=event.get('state') if is_exit else 'TRIGGER') if status.get('status')=='github_accepted' else None;results.append(status)
                continue
            request = urllib.request.Request(f'https://api.github.com/repos/{repo}/issues',
                data=json.dumps({k:message[k] for k in ('title','body')}).encode(),
                headers={'Authorization':f'Bearer {token}','Accept':'application/vnd.github+json',
                         'Content-Type':'application/json','User-Agent':'Suhail-Hunter-readonly'})
            with urllib.request.urlopen(request,timeout=10) as response:
                result=json.load(response)
            status={'status':'github_accepted','issue_number':result['number'],'url':result['html_url']}
        except Exception as exc:
            status={'status':'uncertain_no_automatic_resend','error_type':type(exc).__name__}
        temporary=receipt.with_suffix('.tmp');temporary.write_text(json.dumps(status),encoding='utf-8');temporary.replace(receipt);ledger.mark(event.get('scenario_id'),channel='github',kind=event.get('state') if is_exit else 'TRIGGER') if status.get('status')=='github_accepted' else None;results.append(status)
    return results
