"""Independent Telegram delivery, current-user encrypted credentials, one TEST."""
from datetime import datetime,timezone
import json
from pathlib import Path
import urllib.request
import urllib.parse

from github_signal_delivery import recommendation, exit_message
from operational_gate import DailyNotificationGate, ScenarioDeliveryLedger


def default_config():
    return Path.home()/'.local/share/suhail-hunter/telegram/credentials.dpapi'


def load_credentials(path=None):
    import win32crypt
    from ibkr_mcp_client import _oauth_path_is_private
    path=Path(path or default_config())
    if not path.exists():return None
    if not _oauth_path_is_private(path):raise PermissionError('Private credential ACL required')
    raw=win32crypt.CryptUnprotectData(path.read_bytes(),None,None,None,0)[1]
    return json.loads(raw.decode('utf-8'))


def save_credentials(token,chat_id,path=None):
    import re
    import win32crypt
    from ibkr_mcp_client import _protect_oauth_path
    if not re.fullmatch(r'[0-9]+:[A-Za-z0-9_-]{20,}',token.strip()):raise ValueError('Invalid bot token format')
    if not re.fullmatch(r'-?[0-9]+|@[A-Za-z0-9_]{5,}',chat_id.strip()):raise ValueError('Invalid chat identifier')
    path=Path(path or default_config());path.parent.mkdir(parents=True,exist_ok=True)
    _protect_oauth_path(path.parent,directory=True)
    raw=json.dumps({'token':token.strip(),'chat_id':chat_id.strip()}).encode()
    sealed=win32crypt.CryptProtectData(raw,'Suhail Hunter Telegram',None,None,None,0)
    temporary=path.with_suffix('.tmp');temporary.touch();_protect_oauth_path(temporary)
    temporary.write_bytes(sealed);temporary.replace(path)


def send_once(credentials,text,receipt):
    receipt=Path(receipt)
    if receipt.exists():return {'status':'deduplicated'}
    receipt.parent.mkdir(parents=True,exist_ok=True)
    with receipt.open('x',encoding='utf-8') as stream:
        json.dump({'status':'reserved','time':datetime.now(timezone.utc).isoformat()},stream)
    try:
        data=urllib.parse.urlencode({'chat_id':credentials['chat_id'],'text':text}).encode()
        req=urllib.request.Request('https://api.telegram.org/bot'+credentials['token']+'/sendMessage',data=data)
        with urllib.request.urlopen(req,timeout=10) as response:result=json.load(response)
        if not result.get('ok'):raise ValueError('Telegram did not accept message')
        status={'status':'telegram_accepted','message_id':result['result']['message_id'],
                'time':datetime.now(timezone.utc).isoformat(),'human_read_verified':False}
    except Exception as exc:
        status={'status':'uncertain_no_automatic_resend','error_type':type(exc).__name__,
                'http_status':getattr(exc,'code',None)}
    temporary=receipt.with_suffix('.tmp');temporary.write_text(json.dumps(status),encoding='utf-8');temporary.replace(receipt);return status


def verify_once(directory,heartbeat):
    if heartbeat.get('status')!='ok':return None
    credentials=load_credentials()
    if not credentials:return {'status':'telegram_credentials_unavailable'}
    receipt=Path(directory)/'telegram-delivery'/'verification.json'
    if receipt.exists():return None
    return send_once(credentials,'🧪 تحقق واحد فقط — سهيل هنتر\n'
                     'هذه رسالة اختبار اتصال وليست توصية تداول.\n'
                     'رصد ES اللحظي مفعّل؛ لا صفقات. UTC: '+datetime.now(timezone.utc).isoformat(),receipt)


def deliver(events,heartbeat,directory,gate=None,ledger=None,now=None):
    credentials=load_credentials()
    if not credentials:return []
    now=now or datetime.now(timezone.utc)
    gate=gate or DailyNotificationGate.from_env(directory)
    ledger=ledger or ScenarioDeliveryLedger.from_directory(directory)
    results=[]
    for event in events:
        is_exit=event.get('state') in ('EXIT','INVALIDATION')
        if is_exit and not ledger.has(event.get('scenario_id'),channel='telegram'):
            results.append({'event_id':event.get('event_id'),'status':'blocked','reason':'trigger_not_delivered_on_channel'});continue
        message,reason=(exit_message(event,heartbeat,now) if is_exit
                        else recommendation(event,heartbeat,now))
        if not message:
            results.append({'event_id':event.get('event_id'),'status':'blocked','reason':reason});continue
        receipt=Path(directory)/'telegram-delivery'/(message['key']+'.json')
        if receipt.exists():
            try: prior=json.loads(receipt.read_text(encoding='utf-8'))
            except (OSError,ValueError): prior={}
            if prior.get('status')=='telegram_accepted':
                ledger.mark(event.get('scenario_id'),channel='telegram',kind=event.get('state') if is_exit else 'TRIGGER')
            results.append({'status':'deduplicated','key':message['key']});continue
        allowed,gate_reason=gate.reserve_event({**event,'key':message['key']},channel='telegram',now=now)
        if not allowed:
            results.append({'event_id':event.get('event_id'),'status':'blocked','reason':gate_reason});continue
        body=message['body'].split('<!--',1)[0]
        result=send_once(credentials,body,receipt)
        if result.get('status')=='telegram_accepted':
            ledger.mark(event.get('scenario_id'),channel='telegram',kind=event.get('state') if is_exit else 'TRIGGER')
        results.append(result)
    return results
