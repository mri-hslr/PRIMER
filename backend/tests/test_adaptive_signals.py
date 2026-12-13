from datetime import datetime, timedelta, timezone
import unittest

from core.adaptive_signals import calculate_update_weight, response_time_ms


class AdaptiveSignalTests(unittest.TestCase):
    def _weight(self, hints, response_ms, *, correct=True, enabled=True):
        return calculate_update_weight(
            hints,
            response_ms,
            [20_000, 20_000, 20_000],
            hint_weights=(1.0, 0.6, 0.35, 0.15),
            use_time_signals=enabled,
            fallback_median_ms=20_000,
            fast_floor_ms=2_500,
            fast_median_fraction=0.25,
            fast_correct_weight=0.8,
            slow_floor_ms=90_000,
            slow_median_multiple=3.0,
            slow_correct_weight=0.9,
            correct=correct,
        )

    def test_hint_weights_are_monotonic_and_capped(self):
        weights = [self._weight(hints, None)[0] for hints in range(5)]
        self.assertEqual(weights, [1.0, 0.6, 0.35, 0.15, 0.15])

    def test_fast_and_slow_correct_signals_adjust_weight(self):
        fast, fast_low_confidence = self._weight(0, 2_000)
        slow, slow_low_confidence = self._weight(0, 100_000)
        self.assertAlmostEqual(fast, 0.8)
        self.assertAlmostEqual(slow, 0.9)
        self.assertFalse(fast_low_confidence)
        self.assertTrue(slow_low_confidence)

    def test_wrong_answer_time_does_not_adjust_weight_and_switch_disables_time(self):
        wrong, low_confidence = self._weight(1, 200_000, correct=False)
        disabled, disabled_low_confidence = self._weight(0, 200_000, enabled=False)
        self.assertAlmostEqual(wrong, 0.6)
        self.assertTrue(low_confidence)
        self.assertAlmostEqual(disabled, 1.0)
        self.assertFalse(disabled_low_confidence)

    def test_server_time_is_injectable_and_caps_long_sessions(self):
        start = datetime(2025, 1, 1, tzinfo=timezone.utc)
        end = start + timedelta(seconds=12)
        self.assertEqual(response_time_ms(start, end, 30_000), 12_000)
        self.assertIsNone(response_time_ms(start, end, 10_000))
        self.assertIsNone(response_time_ms(None, end, 30_000))


if __name__ == "__main__":
    unittest.main()
