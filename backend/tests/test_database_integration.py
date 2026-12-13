"""Integration tests for an explicitly configured isolated PostgreSQL test DB.

Set TEST_DATABASE_URL to a database whose name contains "test" and apply
migrations 001–010 before running. Remote hosts require an explicit opt-in and
must differ from DATABASE_URL. This module never connects through a pooler.
"""

from __future__ import annotations

import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4
from unittest.mock import patch

import psycopg
from psycopg.conninfo import conninfo_to_dict
from werkzeug.security import generate_password_hash
from config import DATABASE_URL as CONFIG_DATABASE_URL


LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1", ""}


def database_url_skip_reason(
    test_database_url: str | None,
    database_url: str | None,
    allow_remote: str | None,
) -> str | None:
    """Return a safe skip reason, or None when the test DB URL is allowed."""
    if not test_database_url:
        return "TEST_DATABASE_URL is not configured"
    try:
        test_info = conninfo_to_dict(test_database_url)
    except Exception:
        return "TEST_DATABASE_URL is invalid"

    host = (test_info.get("host") or "").strip().lower()
    test_dbname = (test_info.get("dbname") or "").strip()
    hosts = [part.strip() for part in host.split(",") if part.strip()]
    is_loopback = not hosts or all(part in LOOPBACK_HOSTS for part in hosts)
    host_labels = [label for part in hosts for label in part.split(".")]
    if not is_loopback and any(label.endswith("-pooler") for label in host_labels):
        return "Skipping remote test database: pooler hosts are not allowed; use a direct PostgreSQL host"
    if not test_dbname or "test" not in test_dbname.lower():
        return "Integration tests require a database name containing 'test'"
    if is_loopback:
        return None
    if allow_remote != "1":
        return "Remote test database is disabled; set PRIMER_ALLOW_REMOTE_TEST_DB=1 to opt in"
    if not database_url:
        return "Remote test database requires DATABASE_URL so its database name can be checked"
    try:
        real_dbname = (conninfo_to_dict(database_url).get("dbname") or "").strip()
    except Exception:
        return "DATABASE_URL is invalid; cannot verify the remote test database name"
    if not real_dbname:
        return "DATABASE_URL has no database name; cannot verify the remote test database"
    if test_dbname.lower() == real_dbname.lower():
        return "Remote test database name must differ from the DATABASE_URL database name"
    return None


class TestDatabaseUrlGuard(unittest.TestCase):
    def test_loopback_rule_remains_allowed_without_remote_opt_in(self):
        self.assertIsNone(database_url_skip_reason(
            "postgresql://user:pass@localhost/primer_test", None, None
        ))

    def test_remote_host_requires_explicit_opt_in(self):
        reason = database_url_skip_reason(
            "postgresql://user:pass@db.example.test/primer_test",
            "postgresql://user:pass@db.example.test/primer_dev",
            None,
        )
        self.assertIn("PRIMER_ALLOW_REMOTE_TEST_DB=1", reason)

    def test_remote_host_requires_test_database_name(self):
        reason = database_url_skip_reason(
            "postgresql://user:pass@db.example.test/primer_dev",
            "postgresql://user:pass@db.example.test/primer",
            "1",
        )
        self.assertIn("containing 'test'", reason)

    def test_remote_host_requires_database_url_with_a_different_database(self):
        test_url = "postgresql://user:pass@db.example.test/primer_test"
        self.assertIn("requires DATABASE_URL", database_url_skip_reason(test_url, None, "1"))
        self.assertIn(
            "must differ",
            database_url_skip_reason(
                test_url,
                "postgresql://other:secret@prod.example.test/primer_test",
                "1",
            ),
        )

    def test_remote_pooler_host_is_rejected_with_clear_reason(self):
        reason = database_url_skip_reason(
            "postgresql://user:pass@ep-example-pooler.region.aws.neon.tech/primer_test",
            "postgresql://user:pass@db.example.test/primer_dev",
            "1",
        )
        self.assertIn("pooler hosts are not allowed", reason)

    def test_remote_host_allowed_only_when_every_remote_guard_passes(self):
        self.assertIsNone(database_url_skip_reason(
            "postgresql://user:pass@db.example.test/primer_test",
            "postgresql://user:pass@db.example.test/primer_dev",
            "1",
        ))


class DatabaseIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.database_url = os.environ.get("TEST_DATABASE_URL")
        configured_database_url = os.environ.get("DATABASE_URL") or CONFIG_DATABASE_URL
        skip_reason = database_url_skip_reason(
            cls.database_url,
            configured_database_url,
            os.environ.get("PRIMER_ALLOW_REMOTE_TEST_DB"),
        )
        if skip_reason:
            raise unittest.SkipTest(skip_reason)
        # This integration suite intentionally never uses DATABASE_URL.
        import core.db as db
        db.DATABASE_URL = cls.database_url
        db._pool = None

        with psycopg.connect(cls.database_url) as conn:
            tables = {row[0] for row in conn.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = current_schema()"
            )}
            required = {
                "users", "skills", "bkt_parameters", "mastery_state",
                "polynomial_questions", "question_assignments", "interactions",
                "schema_migrations", "practice_sessions", "student_profile", "agent_runs",
            }
            if not required.issubset(tables):
                raise unittest.SkipTest("Apply migrations 001–012 to the isolated test database first")
            active_column = conn.execute(
                "SELECT 1 FROM information_schema.columns WHERE table_schema = current_schema() AND table_name = 'users' AND column_name = 'is_active'"
            ).fetchone()
            if not active_column:
                raise unittest.SkipTest("The isolated test database needs migration 006")
            trained_migration = conn.execute(
                "SELECT 1 FROM schema_migrations WHERE filename = %s",
                ("007_trained_bkt_global_parameters.sql",),
            ).fetchone()
            if not trained_migration:
                raise unittest.SkipTest("The isolated test database needs migration 007")
            latest_migration = conn.execute(
                "SELECT 1 FROM schema_migrations WHERE filename = %s",
                ("012_sessions_agent.sql",),
            ).fetchone()
            if not latest_migration:
                raise unittest.SkipTest("Apply migrations 008–012 to the isolated test database first")
            cls.concept_id = f"test.integration.{uuid4().hex[:12]}"
            cls.external_id = f"test.integration.{uuid4()}"
            conn.execute(
                "INSERT INTO skills (concept_id, name, sort_order, description) VALUES (%s, %s, %s, %s)",
                (cls.concept_id, "Integration Test Concept", 30000, "Temporary local test concept."),
            )
            from core.bkt_parameters import BKT_MODEL
            parameters = BKT_MODEL.parameters_for(cls.concept_id).as_record()
            conn.execute(
                """INSERT INTO bkt_parameters
                   (concept_id, p_l0, p_t, p_g, p_s, source, fitted_on_n)
                   VALUES (%s, %s, %s, %s, %s, 'fitted', %s)""",
                (
                    cls.concept_id,
                    parameters["p_l0"], parameters["p_t"],
                    parameters["p_g"], parameters["p_s"],
                    BKT_MODEL.training_interactions,
                ),
            )
            conn.execute(
                """INSERT INTO polynomial_questions
                   (external_id, concept_id, difficulty, question_text, answer, check_payload)
                   VALUES (%s, %s, 30, 'What is 2 + 2?', '4', %s::jsonb)""",
                (cls.external_id, cls.concept_id, '{"kind":"zero_linear","a":1,"b":-4}'),
            )
        cls.original_jwt_secret = os.environ.get("JWT_SECRET")
        os.environ["JWT_SECRET"] = "local-integration-test-secret-over-32-bytes"
        from app import create_app
        cls.app = create_app()
        cls.app.config.update(TESTING=True)

    @classmethod
    def tearDownClass(cls):
        if not getattr(cls, "database_url", None) or not hasattr(cls, "concept_id"):
            return
        import core.db as db
        if db._pool is not None:
            db._pool.close()
            db._pool = None
        with psycopg.connect(cls.database_url) as conn:
            conn.execute("DELETE FROM polynomial_questions WHERE concept_id = %s", (cls.concept_id,))
            conn.execute("DELETE FROM bkt_parameters WHERE concept_id = %s", (cls.concept_id,))
            conn.execute("DELETE FROM skills WHERE concept_id = %s", (cls.concept_id,))
        if cls.original_jwt_secret is None:
            os.environ.pop("JWT_SECRET", None)
        else:
            os.environ["JWT_SECRET"] = cls.original_jwt_secret

    def setUp(self):
        from core.auth import generate_token
        self.client = self.app.test_client()
        email = f"{uuid4().hex}@test.invalid"
        with psycopg.connect(self.database_url) as conn:
            row = conn.execute(
                "INSERT INTO users (email, display_name, password_hash, role) VALUES (%s, 'Test Learner', %s, 'student') RETURNING id",
                (email, generate_password_hash("local-test-password")),
            ).fetchone()
        self.user_id = row[0]
        self.token = generate_token(self.user_id, "student")
        self.headers = {"Authorization": f"Bearer {self.token}"}

    def tearDown(self):
        with psycopg.connect(self.database_url) as conn:
            conn.execute("DELETE FROM users WHERE id = %s", (self.user_id,))

    def create_assignment(self, user_id=None):
        from core.repository import get_or_create_active_assignment
        return get_or_create_active_assignment(user_id or self.user_id, self.concept_id, 30)

    def test_active_assignment_creation_reuse_and_private_payload_boundary(self):
        first = self.client.get(f"/api/assignments/active?concept_id={self.concept_id}", headers=self.headers)
        second = self.client.get(f"/api/assignments/active?concept_id={self.concept_id}", headers=self.headers)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json["assignment"]["assignment_id"], second.json["assignment"]["assignment_id"])
        self.assertNotIn("answer", first.json["assignment"])
        self.assertNotIn("check_payload", first.json["assignment"])

    def test_assignment_ownership_correctness_and_duplicate_submission(self):
        assignment = self.create_assignment()
        response = self.client.post(
            f"/api/assignments/{assignment['assignment_id']}/answer",
            headers=self.headers, json={"answer": "4"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json["result"]["correct"])
        duplicate = self.client.post(
            f"/api/assignments/{assignment['assignment_id']}/answer",
            headers=self.headers, json={"answer": "4"},
        )
        self.assertEqual(duplicate.status_code, 404)

        other = self._make_other_user()
        stolen = self.client.post(
            f"/api/assignments/{other['assignment_id']}/answer",
            headers=self.headers, json={"answer": "4"},
        )
        self.assertEqual(stolen.status_code, 404)

    def test_incorrect_answer_is_stored_as_server_computed_result(self):
        assignment = self.create_assignment()
        response = self.client.post(
            f"/api/assignments/{assignment['assignment_id']}/answer",
            headers=self.headers, json={"answer": "3"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json["result"]["correct"])

    def test_trained_bkt_mastery_persists_and_feeds_learning_map_and_policy(self):
        from core.bkt_parameters import BKT_MODEL
        from core.learning import get_or_create_suggested_assignment
        from core.policy import choose_action

        initial_l0 = BKT_MODEL.parameters_for(self.concept_id).l0
        initial_map = self.client.get("/api/learning-map", headers=self.headers)
        initial_concept = next(
            item for item in initial_map.json["concepts"]
            if item["concept_id"] == self.concept_id
        )
        self.assertAlmostEqual(initial_concept["estimated_understanding"], initial_l0)

        assignment = self.create_assignment()
        correct = self.client.post(
            f"/api/assignments/{assignment['assignment_id']}/answer",
            headers=self.headers, json={"answer": "4"},
        )
        self.assertEqual(correct.status_code, 200)
        mastery_after_correct = correct.json["result"]["estimated_understanding_after"]
        self.assertAlmostEqual(correct.json["result"]["estimated_understanding_before"], initial_l0)

        with psycopg.connect(self.database_url) as conn:
            persisted = conn.execute(
                "SELECT p_known FROM mastery_state WHERE user_id = %s AND concept_id = %s",
                (self.user_id, self.concept_id),
            ).fetchone()[0]
        self.assertAlmostEqual(persisted, mastery_after_correct)

        map_response = self.client.get("/api/learning-map", headers=self.headers)
        progress_response = self.client.get("/api/progress", headers=self.headers)
        mapped = next(item for item in map_response.json["concepts"] if item["concept_id"] == self.concept_id)
        progressed = next(item for item in progress_response.json["concepts"] if item["concept_id"] == self.concept_id)
        self.assertAlmostEqual(mapped["estimated_understanding"], mastery_after_correct)
        self.assertAlmostEqual(progressed["estimated_understanding"], mastery_after_correct)

        action, difficulty = choose_action(mastery_after_correct, [1])
        expected_target = {"easy": 30, "medium": 60, "hard": 85}[difficulty]
        with patch("core.learning.get_or_create_active_assignment_in_transaction", return_value={"assignment_id": "next"}) as create_next:
            result = get_or_create_suggested_assignment(self.user_id, self.concept_id)
        self.assertEqual(result["assignment_id"], "next")
        self.assertEqual(create_next.call_args.args[2], self.concept_id)
        self.assertEqual(create_next.call_args.args[3], expected_target)
        self.assertTrue(action)

        # A fresh pool-backed API read must recover the same persisted estimate.
        import core.db as db
        db._pool.close()
        db._pool = None
        restarted = self.client.get("/api/learning-map", headers=self.headers)
        restarted_concept = next(item for item in restarted.json["concepts"] if item["concept_id"] == self.concept_id)
        self.assertAlmostEqual(restarted_concept["estimated_understanding"], mastery_after_correct)

        # A second student starts from the prior independently and updates only their row.
        other = self._make_other_user()
        other_assignment = self.create_assignment(user_id=other["user_id"])
        other_headers = {"Authorization": f"Bearer {other['token']}"}
        incorrect = self.client.post(
            f"/api/assignments/{other_assignment['assignment_id']}/answer",
            headers=other_headers, json={"answer": "3"},
        )
        self.assertEqual(incorrect.status_code, 200)
        self.assertAlmostEqual(
            incorrect.json["result"]["estimated_understanding_before"], initial_l0
        )
        with psycopg.connect(self.database_url) as conn:
            states = conn.execute(
                "SELECT user_id, p_known FROM mastery_state WHERE concept_id = %s AND user_id IN (%s, %s)",
                (self.concept_id, self.user_id, other["user_id"]),
            ).fetchall()
        self.assertEqual(len(states), 2)
        self.assertNotAlmostEqual(states[0][1], states[1][1])

    def test_transaction_rolls_back_interaction_if_completion_write_fails(self):
        assignment = self.create_assignment()
        with patch("core.answer_service.mark_assignment_answered_in_transaction", side_effect=RuntimeError("injected local test failure")):
            response = self.client.post(
                f"/api/assignments/{assignment['assignment_id']}/answer",
                headers=self.headers, json={"answer": "4"},
            )
        self.assertEqual(response.status_code, 500)
        with psycopg.connect(self.database_url) as conn:
            status = conn.execute("SELECT status FROM question_assignments WHERE id = %s", (assignment["assignment_id"],)).fetchone()[0]
            count = conn.execute("SELECT COUNT(*) FROM interactions WHERE assignment_id = %s", (assignment["assignment_id"],)).fetchone()[0]
        self.assertEqual(status, "active")
        self.assertEqual(count, 0)

    def test_concurrent_answer_submission_allows_only_one_commit(self):
        assignment = self.create_assignment()
        barrier = Barrier(2)

        def submit():
            with self.app.test_client() as client:
                barrier.wait(timeout=5)
                return client.post(
                    f"/api/assignments/{assignment['assignment_id']}/answer",
                    headers=self.headers, json={"answer": "4"},
                ).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = sorted(pool.map(lambda _index: submit(), range(2)))
        self.assertEqual(statuses, [200, 404])

    def test_map_and_progress_are_isolated_by_authenticated_user(self):
        assignment = self.create_assignment()
        answered = self.client.post(
            f"/api/assignments/{assignment['assignment_id']}/answer",
            headers=self.headers, json={"answer": "4"},
        )
        self.assertEqual(answered.status_code, 200)
        other = self._make_other_user()
        other_token = other["token"]
        headers = {"Authorization": f"Bearer {other_token}"}
        map_response = self.client.get("/api/learning-map", headers=headers)
        progress_response = self.client.get("/api/progress", headers=headers)
        self.assertEqual(map_response.status_code, 200)
        concept = next(item for item in map_response.json["concepts"] if item["concept_id"] == self.concept_id)
        self.assertEqual(concept["interaction_count"], 0)
        self.assertEqual(progress_response.json["recent_activity"], [])

    def _make_other_user(self):
        from core.auth import generate_token
        email = f"{uuid4().hex}@test.invalid"
        with psycopg.connect(self.database_url) as conn:
            user_id = conn.execute(
                "INSERT INTO users (email, display_name, password_hash, role) VALUES (%s, 'Other Test Learner', %s, 'student') RETURNING id",
                (email, generate_password_hash("local-test-password")),
            ).fetchone()[0]
        self.addCleanup(self._delete_user, user_id)
        assignment = self.create_assignment(user_id)
        return {"user_id": user_id, "token": generate_token(user_id, "student"), **assignment}

    def _delete_user(self, user_id):
        with psycopg.connect(self.database_url) as conn:
            conn.execute("DELETE FROM users WHERE id = %s", (user_id,))


if __name__ == "__main__":
    unittest.main()
