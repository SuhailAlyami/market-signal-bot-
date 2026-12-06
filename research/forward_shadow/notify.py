"""Telegram text for the forward shadow test: the paper trades of the latest session plus the running tally.
Research only: paper trades of frozen rules, not advice, no orders. Usage: notify.py shadow.json out.txt
Writes an empty file when the latest session has no shadow trade (nothing to send). A verdict can only change on a
day with a trade, so verdicts are reported with that day's trades and never repeated on empty days."""
import json
import sys

RULES = ('ENGULF', 'FVG50', 'LRUN', 'ASIA4H', 'EXPVIX')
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
    lines, tally = [], []
    for k in RULES:
        s = res.get(k) or {}
        for t in s.get('trades', []):
            if t['day'] == day:
                if k == 'EXPVIX':
                    lines.append(f"• {k}: {SIDE.get(t['side'], t['side'])} ATM عند {t['entry']} علاوة تقديرية {t['premium']}"
                                 f" ← بعد 30 دقيقة SPX {t['exit']} {'✅' if t['points'] > 0 else '❌'} {t['points']:+.1f} نقطة"
                                 f" ({100*t['R']:+.0f}% من العلاوة، تقدير بنموذج)")
                else:
                    lines.append(f"• {k}: {SIDE.get(t['side'], t['side'])} دخول {t['entry']} وقف {t['stop']} هدف {t['target']}"
                                 f" ← خروج {t['exit']} {outcome(t)}")
        v = s.get('verdict', 'COLLECTING (0/30)')
        mark = '🎯 نجاح مثبت' if v == 'PROMOTE' else '⛔ سقطت' if v == 'DROP' else v
        tally.append(f"{k}: {s.get('n', 0)} صفقة، متوسط {s.get('avg_R', 0):+}R، فوز {s.get('win_pct', 0)}% — {mark}")
    if not lines or not any((res.get(k) or {}).get('verdict') == 'PROMOTE' for k in RULES):
        return ''   # owner 2026-12-06: message only on a proven rule
    head = '🎯 قاعدة نجحت في الاختبار الأمامي' if any((res.get(k) or {}).get('verdict') == 'PROMOTE' for k in RULES) \
        else f'📒 صفقات ورقية {day}'
    body = [head, '(اختبار أمامي لقواعد مجمّدة على بيانات Yahoo المتأخرة، بحث فقط وليست توصية)', '']
    body += lines
    body += ['', 'المجموع منذ 2026-12-05 (الحكم عند 30 صفقة):'] + tally
    return '\n'.join(body)


if __name__ == '__main__':
    res = json.load(open(sys.argv[1], encoding='utf-8'))
    open(sys.argv[2], 'w', encoding='utf-8').write(build(res))
