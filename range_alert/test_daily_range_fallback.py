import sys, unittest
from datetime import date, datetime, timezone
from unittest.mock import patch
sys.path.insert(0, 'range_alert')
import daily_range as D

def chart(bars):
    return {'timestamp': [int(t.timestamp()) for t, _ in bars],
            'indicators': {'quote': [{'close': [c for _, c in bars]}]}}

class IntradayCloseTest(unittest.TestCase):
    def test_last_late_bar_of_session(self):
        bars = [(datetime(2026,12,22,15,50,tzinfo=D.NY), 7310.0),
                (datetime(2026,12,22,15,55,tzinfo=D.NY), 7315.88),
                (datetime(2026,12,23,9,30,tzinfo=D.NY), 7330.0)]
        with patch.object(D, 'yahoo_chart', return_value=chart(bars)):
            self.assertEqual(D.intraday_close('^GSPC', date(2026,12,22)), 7315.88)
    def test_fail_closed_without_late_bar(self):
        bars = [(datetime(2026,12,22,12,0,tzinfo=D.NY), 7300.0)]
        with patch.object(D, 'yahoo_chart', return_value=chart(bars)):
            with self.assertRaises(D.DataUnavailable):
                D.intraday_close('^GSPC', date(2026,12,22))

if __name__ == '__main__':
    unittest.main()
