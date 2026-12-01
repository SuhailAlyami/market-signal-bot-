"""Start-time gate for scheduled workflows (GitHub cron can start hours late, or early slots start hours early).

python range_alert/wait_gate.py <workflow_file> <HH:MM New York target>
- On a non-session day: go=false.
- Before the target: sleep until it if that is at most MAX_WAIT minutes away; otherwise sleep MAX_WAIT, start a fresh
  workflow_dispatch run of the same workflow (dispatched runs start promptly) and output go=false.
- At or after the target: go=true at once (the job itself decides if it is too late).
Writes go=true|false to $GITHUB_OUTPUT."""
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from daily_range import CAL, NY  # noqa: E402

MAX_WAIT = 300   # minutes; a GitHub job is capped at 6 h


def relay(workflow):
    repo, token = os.environ.get('GITHUB_REPOSITORY'), os.environ.get('GITHUB_TOKEN')
    if not repo or not token:
        print('RELAY_SKIPPED (no GITHUB_TOKEN)'); return False
    req = urllib.request.Request(f'https://api.github.com/repos/{repo}/actions/workflows/{workflow}/dispatches',
                                 data=json.dumps({'ref': 'main'}).encode(), method='POST',
                                 headers={'Authorization': f'Bearer {token}', 'Accept': 'application/vnd.github+json'})
    urllib.request.urlopen(req, timeout=30)
    print('RELAYED'); return True


def gate(workflow, target, now_fn=lambda: datetime.now(timezone.utc), sleep=time.sleep, relay_fn=relay):
    now = now_fn(); x = now.astimezone(NY)
    if not CAL.is_session(x.date().isoformat()):
        print('NO_SESSION_TODAY'); return False
    hh, mm = map(int, target.split(':'))
    wait = ((hh*60 + mm) - (x.hour*60 + x.minute))*60 - x.second
    if wait <= 0:
        return True
    if wait > MAX_WAIT*60:
        sleep(MAX_WAIT*60)
        relay_fn(workflow)
        return False
    sleep(wait)
    return True


if __name__ == '__main__':
    go = gate(sys.argv[1], sys.argv[2])
    print('GO' if go else 'NO_GO')
    out = os.environ.get('GITHUB_OUTPUT')
    if out:
        with open(out, 'a') as f:
            f.write(f'go={"true" if go else "false"}\n')
