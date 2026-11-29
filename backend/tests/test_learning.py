import unittest
from datetime import datetime, timezone

from core.learning import _status_records


def record(concept, order, prerequisites=(), count=0, correct=0, mastery=None, recent=(), prior=.3):
    return {
        "concept_id": concept,
        "name": concept,
        "description": None,
        "sort_order": order,
        "prerequisites": list(prerequisites),
        "interaction_count": count,
        "correct_count": correct,
        "mastery_after": mastery,
        "recent_responses": list(recent),
        "prior_mastery": prior,
        "last_activity_at": datetime.now(timezone.utc) if count else None,
    }


class LearningStatusTests(unittest.TestCase):
    def test_statuses_follow_existing_prerequisite_and_mastery_policy(self):
        rows = [
            record("intro", 1, count=2, correct=2, mastery=.9, recent=(1, 1)),
            record("terms", 2, prerequisites=("intro",)),
            record("locked", 3, prerequisites=("terms",)),
            record("practice", 4, prerequisites=("locked",), count=1, correct=0, mastery=.2, recent=(0,)),
        ]
        result = _status_records(rows)
        by_id = {item["concept_id"]: item for item in result}
        self.assertEqual(by_id["intro"]["status"], "estimated_strong")
        self.assertEqual(by_id["terms"]["status"], "available")
        self.assertEqual(by_id["locked"]["status"], "not_explored")
        self.assertFalse(by_id["locked"]["available"])
        self.assertEqual(by_id["practice"]["status"], "needs_reinforcement")
        self.assertTrue(by_id["practice"]["available"])


if __name__ == "__main__":
    unittest.main()
