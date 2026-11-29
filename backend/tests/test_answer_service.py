import unittest
from contextlib import AbstractContextManager
from pathlib import Path
from unittest.mock import patch

from core.answer_service import submit_answer
from core.repository import (
    _safe_assignment,
    get_assignment_for_grading_in_transaction,
    get_or_create_active_assignment_in_transaction,
)


class FakeTransaction(AbstractContextManager):
    def __init__(self, conn):
        self.conn = conn
        self.exit_exception = None

    def __enter__(self):
        return self.conn

    def __exit__(self, exc_type, exc, tb):
        self.exit_exception = exc
        return False


class FakeCursor(AbstractContextManager):
    def __init__(self, result=None):
        self.sql = ""
        self.params = None
        self.results = list(result) if isinstance(result, list) else [result]

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, sql, params):
        self.sql, self.params = sql, params

    def fetchone(self):
        return self.results.pop(0) if self.results else None


class FakeConnection:
    def __init__(self, results=()):
        self.last_cursor = None
        self.results = list(results)

    def cursor(self, **_kwargs):
        result = self.results.pop(0) if self.results else None
        self.last_cursor = FakeCursor(result)
        return self.last_cursor


class AnswerServiceTests(unittest.TestCase):
    def _run_service(self, correct, mark_side_effect=None):
        events = []
        conn = object()
        transaction = FakeTransaction(conn)
        self.last_transaction = transaction
        assignment = {
            "assignment_id": "00000000-0000-0000-0000-000000000001",
            "question_id": "00000000-0000-0000-0000-000000000002",
            "concept_id": "c9.poly.intro", "external_id": "q-1",
            "question_text": "Question", "check_payload": {"kind": "test"},
            "difficulty": 30,
        }
        patches = [
            patch("core.answer_service.connection", return_value=transaction),
            patch("core.answer_service.lock_student", side_effect=lambda _conn, uid: events.append("lock") or uid),
            patch("core.answer_service.get_assignment_for_grading_in_transaction", side_effect=lambda *_args: events.append("assignment") or assignment),
            patch("core.answer_service.grade_answer", return_value=correct),
            patch("core.answer_service.get_bkt_parameters_in_transaction", return_value={"p_l0": .3, "p_t": .2, "p_g": .2, "p_s": .1}),
            patch("core.answer_service.get_current_mastery_in_transaction", return_value=.3),
            patch("core.answer_service.get_recent_responses_in_transaction", return_value=[]),
            patch("core.answer_service.insert_interaction_in_transaction", return_value=55),
            patch(
                "core.answer_service.upsert_mastery_state_in_transaction",
                side_effect=lambda *_args: events.append("persist"),
            ),
            patch(
                "core.answer_service.mark_assignment_answered_in_transaction",
                side_effect=mark_side_effect or (lambda *_args: events.append("mark")),
            ),
        ]
        entered = []
        try:
            for item in patches:
                entered.append(item.start())
            result = submit_answer(user_id=7, assignment_id=assignment["assignment_id"], student_answer="learner response")
            return result, events, transaction, entered
        except Exception:
            for item in reversed(patches):
                item.stop()
            raise

    def test_correct_and_incorrect_results_come_from_grader_and_bkt_service(self):
        for is_correct in (True, False):
            result, events, transaction, patches = self._run_service(is_correct)
            for item in reversed(patches):
                item.stop()
            self.assertEqual(result["correct"], is_correct)
            self.assertEqual(result["interaction_id"], 55)
            self.assertEqual(events, ["lock", "assignment", "persist", "mark"])
            self.assertIsNone(transaction.exit_exception)

    def test_service_failure_exits_transaction_with_exception_for_rollback(self):
        marker = RuntimeError("write failure")
        with self.assertRaisesRegex(RuntimeError, "write failure"):
            self._run_service(correct=True, mark_side_effect=marker)
        self.assertIs(self.last_transaction.exit_exception, marker)

    def test_assignment_lookup_is_owned_active_and_row_locked(self):
        conn = FakeConnection()
        get_assignment_for_grading_in_transaction(conn, 17, "00000000-0000-0000-0000-000000000001")
        sql = " ".join(conn.last_cursor.sql.lower().split())
        self.assertIn("a.user_id = %s", sql)
        self.assertIn("a.status = 'active'", sql)
        self.assertIn("for update of a", sql)
        self.assertEqual(conn.last_cursor.params[1], 17)

    def test_active_assignment_is_reused_without_creating_another(self):
        active = {
            "assignment_id": "a", "question_id": "q", "external_id": "ext",
            "concept_id": "concept", "difficulty": 30,
            "question_text": "Question", "hints": [],
        }
        conn = FakeConnection([[], [active]])
        result = get_or_create_active_assignment_in_transaction(conn, 7, "concept", 30)
        self.assertEqual(result["assignment_id"], "a")
        self.assertNotIn("answer", result)
        self.assertNotIn("check_payload", result)
        self.assertEqual(len(conn.results), 0)

    def test_active_assignment_creation_uses_question_bank_safe_fields(self):
        question = {
            "id": "q", "external_id": "ext", "concept_id": "concept",
            "difficulty": 30, "question_text": "Question", "hints": [],
        }
        conn = FakeConnection([[], [None, question, {"assignment_id": "a"}]])
        result = get_or_create_active_assignment_in_transaction(conn, 7, "concept", 30)
        self.assertEqual(result["assignment_id"], "a")
        self.assertEqual(result["question_text"], "Question")
        self.assertNotIn("answer", result)
        self.assertNotIn("check_payload", result)
        self.assertEqual(len(conn.results), 0)

    def test_safe_assignment_projection_omits_answer_and_private_check(self):
        safe = _safe_assignment({
            "assignment_id": "a", "question_id": "q", "external_id": "external",
            "concept_id": "c", "difficulty": 30, "question_text": "Q", "hints": [],
            "answer": "private", "check_payload": {"secret": True}, "solution": "private",
        })
        self.assertNotIn("answer", safe)
        self.assertNotIn("check_payload", safe)
        self.assertNotIn("solution", safe)

    def test_student_lock_and_database_index_preserve_single_active_assignment(self):
        source = Path(__file__).resolve().parents[2]
        repository = (source / "backend/core/repository.py").read_text()
        migration = (source / "db/migrations/005_question_assignments.sql").read_text()
        self.assertIn("pg_advisory_xact_lock", repository)
        self.assertIn("question_assignments_one_active_per_student", migration)
        self.assertIn("WHERE status = 'active'", migration)


if __name__ == "__main__":
    unittest.main()
