"""Confluence on the live breakout rule (2.0x volume), pre-registered 2026-11-29 (owner: 'all factors must agree').
A = break direction agrees with the session gap (session open vs previous session close).
B = break direction agrees with VWAP (prior bar close above session VWAP for longs, below for shorts).
A&B both. Same entries/exits as the live rule (target 1.5R). Sets: SPY 60d, 10 stocks <=11-13, 10 stocks after 11-13."""
import sys, statistics as st
src = open('vol_test.py').read().split("SYMS = [")[0]
exec(src)
exec("SYMS = [" + open('vol_test.py').read().split("SYMS = [")[1].split("def day_ci")[0])
def ev_attr(B):
    out = []; day = [b[0].date() for b in B]
    for e in events2(B, 6, 6, 12, 1.5, 0.01, True, vmult=2.0):
        i = next(k for k, b in enumerate(B) if b[0] == e['t'])
        j = i+1
        k0 = i
        while k0 > 0 and day[k0-1] == day[i]: k0 -= 1
        if k0 == 0: continue
        gap = B[k0][1] - B[k0-1][4]
        pv = sum((b[2]+b[3]+b[4])/3*b[5] for b in B[k0:i+1]); vv = sum(b[5] for b in B[k0:i+1])
        vw = pv/vv if vv else B[i][4]
        e['A'] = e['d']*gap > 0; e['B'] = e['d']*(B[i][4]-vw) > 0
        out.append(e)
    return out
spy = load_yahoo('data/SPY_5m_60d.json.gz'); stocks = {s: merged(s) for s in SYMS}
sets = {'SPY 60d': ev_attr(spy),
        'stocks <=11-13': [e for s in SYMS for e in ev_attr([b for b in stocks[s] if b[0].date() <= CUT])],
        'stocks >11-13': [e for s in SYMS for e in ev_attr([b for b in stocks[s] if b[0].date() > CUT])]}
def s(ev):
    if not ev: return 'n=0'
    R = [e['R'] for e in ev]; m = st.mean(R); se = st.pstdev(R)/len(R)**.5
    return f"n={len(R):4d} win {100*sum(r > 0 for r in R)/len(R):3.0f}% avg {m:+.2f}R CI[{m-1.96*se:+.2f},{m+1.96*se:+.2f}]"
for k, ev in sets.items():
    print(k)
    for name, f in (('all (live rule)', lambda e: True), ('A gap agrees', lambda e: e['A']), ('B VWAP agrees', lambda e: e['B']),
                    ('A&B both agree', lambda e: e['A'] and e['B']), ('neither', lambda e: not e['A'] and not e['B'])):
        print(f'   {name:16s} {s([e for e in ev if f(e)])}')
