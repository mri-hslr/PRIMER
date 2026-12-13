from datetime import datetime, timezone
import unittest

from config import TUTOR_CONFIG
from core.adaptive import decide_next
from core.grading import grade_answer
from core.misconceptions import (
    collect_pool_tags,
    load_misconception_fixes,
    match_misconception,
    remediation_for_tag,
)


def history(responses, tag=None):
    return [
        {"response": value, "misconception": tag if value == 0 and tag else None}
        for value in responses
    ]


class AdaptivePolicyTests(unittest.TestCase):
    def context(self, answers, **overrides):
        context = {
            "history_by_concept": {"c.topic": answers},
            "prerequisites": {"c.topic": ["c.high", "c.low", "c.none"]},
            "effective_mastery": {"c.high": 0.8, "c.low": 0.2, "c.none": 0.1},
            "easy_question_counts": {"c.high": 2, "c.low": 1, "c.none": 0},
            "unseen_easy_question_counts": {"c.topic": 4},
            "baseline_concept_id": "c.topic",
            "baseline_difficulty": "medium",
            "normal_difficulty_by_concept": {"c.topic": "medium"},
            "step_back_questions_since": {"c.topic": None},
        }
        context.update(overrides)
        return context

    def test_same_tag_twice_remediates_on_same_topic_easy(self):
        decision = decide_next(self.context(history([0, 1, 0], "sign_flipped")), TUTOR_CONFIG)
        self.assertEqual(decision.action, "REMEDIATE_MISCONCEPTION")
        self.assertEqual(decision.concept_id, "c.topic")
        self.assertEqual(decision.difficulty_label, "easy")

    def test_third_tag_occurrence_steps_back_to_lowest_mastery_assignable_prerequisite(self):
        decision = decide_next(self.context(history([0, 1, 0, 0], "sign_flipped")), TUTOR_CONFIG)
        self.assertEqual(decision.action, "STEP_BACK")
        self.assertEqual(decision.concept_id, "c.low")
        self.assertEqual(decision.difficulty_label, "easy")

    def test_remediation_precedes_generic_wrong_streak_step_back(self):
        answers = [
            {"response": 0, "misconception": "sign_flipped"},
            {"response": 0, "misconception": "sign_flipped"},
            {"response": 0, "misconception": None},
        ]
        decision = decide_next(self.context(answers), TUTOR_CONFIG)
        self.assertEqual(decision.action, "REMEDIATE_MISCONCEPTION")

    def test_three_wrong_in_a_row_steps_back_and_uses_injectable_clock(self):
        now = datetime(2025, 1, 1, tzinfo=timezone.utc)
        decision = decide_next(
            self.context(history([0, 0, 0])), TUTOR_CONFIG, clock=lambda: now
        )
        self.assertEqual(decision.action, "STEP_BACK")
        self.assertEqual(decision.concept_id, "c.low")
        self.assertEqual(decision.step_back_started_at, now.isoformat())

    def test_no_prerequisite_stays_on_topic_with_easy_question(self):
        context = self.context(
            history([0, 0, 0]),
            prerequisites={"c.topic": []},
        )
        decision = decide_next(context, TUTOR_CONFIG)
        self.assertEqual(decision.action, "STEP_BACK")
        self.assertEqual(decision.concept_id, "c.topic")
        self.assertEqual(decision.difficulty_label, "easy")
        self.assertIn("key idea", decision.reason_text)

    def test_step_back_cooldown_avoids_repeating_too_soon(self):
        context = self.context(history([0, 0, 0]), step_back_questions_since={"c.topic": 7})
        decision = decide_next(context, TUTOR_CONFIG)
        self.assertEqual(decision.action, "NORMAL")
        self.assertEqual(decision.reason_code, "STEP_BACK_COOLDOWN")

    def test_step_back_returns_after_two_correct_or_four_questions(self):
        active = {
            "origin_concept_id": "c.topic",
            "target_concept_id": "c.low",
            "step_back_started_at": "2025-01-01T00:00:00+00:00",
        }
        context = self.context(
            [], active_step_back={**active, "target_history": history([1, 1])}
        )
        decision = decide_next(context, TUTOR_CONFIG)
        self.assertEqual((decision.action, decision.concept_id), ("NORMAL", "c.topic"))
        context["active_step_back"] = {**active, "target_history": history([0, 0, 0, 0])}
        decision = decide_next(context, TUTOR_CONFIG)
        self.assertEqual((decision.action, decision.concept_id), ("NORMAL", "c.topic"))

    def test_normal_decision_keeps_existing_baseline(self):
        decision = decide_next(self.context(history([1, 0, 1])), TUTOR_CONFIG)
        self.assertEqual((decision.action, decision.concept_id, decision.difficulty_label), ("NORMAL", "c.topic", "medium"))


class MisconceptionTests(unittest.TestCase):
    def test_second_matching_tag_returns_reviewed_fix(self):
        fix = remediation_for_tag(
            "sign_flipped",
            [{"misconception": "sign_flipped"}],
            TUTOR_CONFIG,
        )
        self.assertEqual(fix["tag"], "sign_flipped")
        self.assertTrue(fix["text"])

    def test_pool_fixes_cover_every_collected_tag(self):
        fixes = load_misconception_fixes()
        self.assertTrue(collect_pool_tags().issubset(fixes))
        self.assertEqual(len(collect_pool_tags()), 99)

    def test_matching_uses_polynomial_equivalence_only_for_supported_grader_kinds(self):
        option = {"text": "x^2 - 1", "misconception": "missed_middle_term"}
        check = {"kind": "expand_power", "answer_coeffs": [1, 2, 1]}
        self.assertFalse(grade_answer(option["text"], check))
        self.assertEqual(match_misconception("(x + 1)(x - 1)", [option], check), option["misconception"])

    def test_matching_does_not_guess_unmatched_answers(self):
        self.assertIsNone(match_misconception("something else", [], {"kind": "poly_op"}))


if __name__ == "__main__":
    unittest.main()
