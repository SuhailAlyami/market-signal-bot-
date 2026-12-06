"""Telegram text for the forward shadow test: the paper trades of the latest session plus the running tally.
Research only: paper trades of frozen rules, not advice, no orders. Usage: notify.py shadow.json out.txt
Writes an empty file when the latest session has no trade and no verdict is final (nothing to send)."""
import json
import sys

RULES = ('ENGULF', 'FVG50', 'LRUN', 'ASIA4H')
SIDE = {1: 'شراء (CALL)', -1: 'بيع (PUT)'}


def outcome(t):
    if t['R'] > 0:
        return f"✅ ربح {t['R']:+.2f}R ({t['points']:+.1f} نقطة بعد التكلفة)"
    if t['R'] < 0:
        return f"❌ خسارة {t['R']:+.2f}R ({t['points']:+.1f} نقطة بعد التكلفة)"
    return f"➖ تعادل ({t['points']:+.1f} نقطة بعد التكلفة)"


def build(res):
    sessions = res.get('spx_sessions') or []
    if not sessions:
        return ''
    day = sessions[-1]
    lines, tally, final = [], [], False
    for k in RULES:
        s = res.get(k) or {}
        for t in s.get('trades', []):
            if t['day'] == day:
                lines.append(f"• {k}: {SIDE.get(t['side'], t['side'])} دخول {t['entry']} وقف {t['stop']} هدف {t['target']}"
                             f" ← خروج {t['exit']} {outcome(t)}")
        v = s.get('verdict', 'COLLECTING (0/30)')
        final = final or v in ('PROMOTE', 'DROP')
        mark = '🎯 نجاح مثبت' if v == 'PROMOTE' else '⛔ سقطت' if v == 'DROP' else v
        tally.append(f"{k}: {s.get('n', 0)} صفقة، متوسط {s.get('avg_R', 0):+}R، فوز {s.get('win_pct', 0)}% — {mark}")
    if not lines and not final:
        return ''
    head = '🎯 قاعدة نجحت في الاختبار الأمامي' if any((res.get(k) or {}).get('verdict') == 'PROMOTE' for k in RULES) \
        else f'📒 صفقات ورقية {day}'
    body = [head, '(اختبار أمامي لقواعد مجمّدة على بيانات Yahoo المتأخرة، بحث فقط وليست توصية)', '']
    body += lines or ['لا صفقات في هذه الجلسة.']
    body += ['', 'المجموع منذ 2026-12-05 (الحكم عند 30 صفقة):'] + tally
    return '\n'.join(body)


if __name__ == '__main__':
    res = json.load(open(sys.argv[1], encoding='utf-8'))
    open(sys.argv[2], 'w', encoding='utf-8').write(build(res))
