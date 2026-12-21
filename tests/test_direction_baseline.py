import unittest

from direction_baseline import label_direction, predict, score

SNAP = {"price": 7350.0, "or_high": 7345.0, "or_low": 7320.0,
        "vwap": 7340.0, "first_candle_open": 7342.0,
        "first_candle_close": 7348.0, "prev_direction": "DOWN"}


class BaselineTests(unittest.TestCase):
    def test_each_baseline_is_interpretable(self):
        self.assertEqual(predict("opening_range", SNAP), "UP")
        self.assertEqual(predict("vwap_side", SNAP), "UP")
        self.assertEqual(predict("first_candle", SNAP), "UP")
        self.assertEqual(predict("majority", SNAP), "DOWN")

    def test_missing_inputs_fail_closed_to_sideways(self):
        for name in ("majority", "opening_range", "vwap_side", "first_candle"):
            self.assertEqual(predict(name, {"price": 7350.0}), "SIDEWAYS")
            self.assertEqual(predict(name, {}), "SIDEWAYS")

    def test_inside_range_and_below_vwap(self):
        snap = {**SNAP, "price": 7330.0}
        self.assertEqual(predict("opening_range", snap), "SIDEWAYS")
        self.assertEqual(predict("vwap_side", snap), "DOWN")

    def test_label_bands_are_frozen_per_horizon(self):
        self.assertEqual(label_direction(2.5, 5), "UP")
        self.assertEqual(label_direction(2.5, 15), "SIDEWAYS")
        self.assertEqual(label_direction(-5.0, "session"), "SIDEWAYS")
        self.assertEqual(label_direction(-5.1, "session"), "DOWN")

    def test_score_accuracy_and_classes(self):
        rows = [
            {"baseline": "vwap_side", "horizon": 15,
             "prediction": "UP", "move_points": 10.0},
            {"baseline": "vwap_side", "horizon": 15,
             "prediction": "UP", "move_points": -10.0},
            {"baseline": "majority", "horizon": 15,
             "prediction": "SIDEWAYS", "move_points": 1.0},
        ]
        s = score(rows)
        self.assertEqual(s[("vwap_side", 15)]["accuracy"], 0.5)
        self.assertEqual(s[("majority", 15)]["accuracy"], 1.0)
        self.assertEqual(s[("vwap_side", 15)]["actual"],
                         {"UP": 1, "DOWN": 1})


if __name__ == "__main__":
    unittest.main()
