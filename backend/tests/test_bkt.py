
import unittest

from core.bkt import bkt_update, predict_correct


class TestBKT(unittest.TestCase):

    
    def test_correct_answer_updates_mastery(self):
        result = bkt_update(0.4, 1, 0.2, 0.2, 0.1)
        self.assertAlmostEqual(result, 0.8)


    def test_wrong_answer_updates_mastery(self):
        result = bkt_update(0.4, 0, 0.2, 0.2, 0.1)
        self.assertAlmostEqual(result, 0.2615384615)

    def test_prediction(self):
        result = predict_correct(0.4, 0.2, 0.1)
        self.assertAlmostEqual(result, 0.48)

    def test_invalid_response(self):
        with self.assertRaises(ValueError):
            bkt_update(0.4, 2, 0.2, 0.2, 0.1)
        with self.assertRaises(ValueError):
            bkt_update(0.4, 1.0, 0.2, 0.2, 0.1)

    def test_boolean_response_rejected(self):
        with self.assertRaises(ValueError):
            bkt_update(0.4, True, 0.2, 0.2, 0.1)

    def test_invalid_probability_rejected(self):
        with self.assertRaises(ValueError):
            bkt_update(1.5, 1, 0.2, 0.2, 0.1)

    def test_nan_rejected(self):
        with self.assertRaises(ValueError):
            predict_correct(float("nan"), 0.2, 0.1)

    def test_boolean_parameters_rejected(self):
        with self.assertRaises(ValueError):
            predict_correct(0.4, True, 0.1)

    def test_mastery_and_prediction_stay_within_probability_bounds(self):
        for response in (0, 1):
            mastery = bkt_update(0.0, response, 0.2, 0.2, 0.1)
            self.assertGreaterEqual(mastery, 0.0)
            self.assertLessEqual(mastery, 1.0)
        prediction = predict_correct(1.0, 0.2, 0.1)
        self.assertGreaterEqual(prediction, 0.0)
        self.assertLessEqual(prediction, 1.0)

    def test_zero_likelihood_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "zero probability"):
            bkt_update(1.0, 1, 0.0, 0.0, 1.0)

    def test_full_weight_preserves_legacy_update_and_hints_reduce_correct_update(self):
        legacy = bkt_update(0.4, 1, 0.2, 0.2, 0.1)
        self.assertEqual(legacy, bkt_update(0.4, 1, 0.2, 0.2, 0.1, weight=1.0))
        weighted = [bkt_update(0.4, 1, 0.2, 0.2, 0.1, weight=w) for w in (1.0, 0.6, 0.35, 0.15)]
        self.assertEqual(weighted, sorted(weighted, reverse=True))

    def test_weight_does_not_change_wrong_answer_update(self):
        legacy = bkt_update(0.4, 0, 0.2, 0.2, 0.1)
        for weight in (0.0, 0.15, 0.6, 1.0):
            self.assertEqual(legacy, bkt_update(0.4, 0, 0.2, 0.2, 0.1, weight=weight))

    def test_weight_is_validated_as_a_probability(self):
        for weight in (-0.1, 1.1, float("nan"), True):
            with self.assertRaises(ValueError):
                bkt_update(0.4, 1, 0.2, 0.2, 0.1, weight=weight)


if __name__ == "__main__":
    unittest.main()
