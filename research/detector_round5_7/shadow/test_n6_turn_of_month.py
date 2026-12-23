import datetime as dt

import n6_turn_of_month as n6


def sessions():
    out = []
    d = dt.date(2027, 1, 4)  # Monday
    while d <= dt.date(2027, 2, 26):
        if d.weekday() < 5:
            out.append((d, 100.0, 101.0))
        d += dt.timedelta(days=1)
    return out


def test_turn_of_month_indices():
    s = sessions()
    idx = n6.signal_indices(s)
    dates = [s[i][0].isoformat() for i in idx]
    # Jan first 3 + last (Jan 29), Feb first 3; Feb last withheld
    # until a March session exists.
    assert dates == ['2027-01-04', '2027-01-05', '2027-01-06',
                     '2027-01-29', '2027-02-01', '2027-02-02',
                     '2027-02-03']


def test_summarize_gate_not_passed_below_50():
    s = n6.summarize([], [{'net_2': 5.0}] * 10)
    assert s['mature_trades'] == 10 and not s['gate_passed']
    assert s['readiness'] == 'NOT_READY' and not s['orders_enabled']
