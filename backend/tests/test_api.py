from __future__ import annotations

import os
from pathlib import Path
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import jwt
from werkzeug.security import generate_password_hash

from app import create_app
from core.auth import generate_token
from core.repository import HintLimitError
from config import FRONTEND_ORIGINS


class ApiContractTests(unittest.TestCase):
    def setUp(self):
        self.old_secret = os.environ.get("JWT_SECRET")
        os.environ["JWT_SECRET"] = "test-secret-that-is-longer-than-32-bytes"
        self.app = create_app()
        self.app.config.update(TESTING=True)
        self.client = self.app.test_client()
        self.user = {
            "id": 42,
            "email": "learner@example.test",
            "display_name": "Learner",
            "role": "student",
            "is_active": True,
        }

    def tearDown(self):
        if self.old_secret is None:
            os.environ.pop("JWT_SECRET", None)
        else:
            os.environ["JWT_SECRET"] = self.old_secret

    def token(self, role="student", expired=False):
        if not expired:
            return generate_token(self.user["id"], role)
        now = datetime.now(timezone.utc)
        return jwt.encode({
            "sub": str(self.user["id"]), "role": role,
            "iat": now - timedelta(days=2), "exp": now - timedelta(days=1),
        }, os.environ["JWT_SECRET"], algorithm="HS256")

    def auth(self, token=None, role="student"):
        return {"Authorization": f"Bearer {token or self.token(role=role)}"}

    @patch("api.routes.create_student_user")
    def test_register_creates_student_and_returns_token(self, create_user):
        create_user.return_value = self.user
        response = self.client.post("/api/register", json={
            "email": self.user["email"], "password": "strong-password",
            "display_name": "Learner", "role": "admin",
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["user"]["role"], "student")
        self.assertNotIn("password_hash", response.json["user"])
        create_user.assert_called_once()

    def test_register_validation_and_legacy_email_alias(self):
        response = self.client.post("/api/register", json={"email": "bad", "password": "12345678"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json["error"]["code"], "INVALID_EMAIL")

    def test_public_registration_preflight_uses_configured_origin(self):
        origin = FRONTEND_ORIGINS[0]
        response = self.client.options("/api/register", headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get("Access-Control-Allow-Origin"), origin)
        self.assertIn("POST", response.headers.get("Access-Control-Allow-Methods", ""))
        self.assertIsNone(response.headers.get("WWW-Authenticate"))

    def test_vite_proxy_default_matches_flask_default_port(self):
        root = Path(__file__).resolve().parents[2]
        vite_config = (root / "frontend/vite.config.ts").read_text()
        backend_config = (root / "backend/config.py").read_text()
        self.assertIn('PORT = int(os.getenv("PORT", "5051"))', backend_config)
        self.assertIn("http://127.0.0.1:5051", vite_config)
        self.assertNotIn("http://127.0.0.1:5000", vite_config)

    @patch("api.routes.create_student_user", side_effect=__import__("psycopg").errors.UniqueViolation("duplicate"))
    def test_duplicate_registration(self, _create_user):
        response = self.client.post("/api/register", json={
            "email": self.user["email"], "password": "strong-password",
        })
        self.assertEqual(response.status_code, 409)

    @patch("api.routes.get_user_by_email")
    def test_login_returns_generic_invalid_credentials(self, get_user):
        get_user.return_value = None
        response = self.client.post("/api/login", json={"email": "no@example.test", "password": "bad"})
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json["error"]["code"], "INVALID_CREDENTIALS")

    @patch("api.routes.get_user_by_email")
    def test_login_success(self, get_user):
        get_user.return_value = {**self.user, "password_hash": generate_password_hash("correct-password")}
        response = self.client.post("/api/login", json={"email": self.user["email"], "password": "correct-password"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("token", response.json)

    @patch("core.auth.get_user_by_id")
    @patch("api.routes.get_user_by_email")
    @patch("api.routes.create_student_user")
    def test_registration_can_immediately_login_and_load_me(self, create_user, get_by_email, get_by_id):
        create_user.side_effect = lambda email, name, password_hash: {
            **self.user, "email": email, "display_name": name, "password_hash": password_hash,
        }
        registered = self.client.post("/api/register", json={
            "email": "  LEARNER@example.test ", "password": "strong-password", "display_name": "Learner",
        })
        self.assertEqual(registered.status_code, 201)
        created = create_user.call_args.args
        get_by_email.return_value = {**self.user, "email": "learner@example.test", "password_hash": created[2]}
        logged_in = self.client.post("/api/login", json={"email": "learner@example.test", "password": "strong-password"})
        self.assertEqual(logged_in.status_code, 200)
        get_by_id.return_value = self.user
        me = self.client.get("/api/me", headers=self.auth(logged_in.json["token"]))
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json["user"]["email"], self.user["email"])

    @patch("api.routes.get_user_by_email")
    def test_login_rejects_wrong_password_and_disabled_user(self, get_user):
        get_user.return_value = {**self.user, "password_hash": generate_password_hash("correct-password")}
        wrong_password = self.client.post("/api/login", json={"email": self.user["email"], "password": "wrong-password"})
        self.assertEqual(wrong_password.status_code, 401)
        get_user.return_value = {**self.user, "is_active": False, "password_hash": generate_password_hash("correct-password")}
        disabled = self.client.post("/api/login", json={"email": self.user["email"], "password": "correct-password"})
        self.assertEqual(disabled.status_code, 401)
        self.assertEqual(disabled.json["error"]["code"], "INVALID_CREDENTIALS")

    @patch("core.auth.get_user_by_id")
    def test_me_requires_current_database_user(self, get_user):
        get_user.return_value = self.user
        response = self.client.get("/api/me", headers=self.auth())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["user"]["id"], self.user["id"])
        self.assertNotIn("is_active", response.json["user"])

    @patch("core.auth.get_user_by_id", return_value=None)
    def test_missing_user_and_expired_token_are_unauthenticated(self, _get_user):
        missing = self.client.get("/api/me", headers=self.auth())
        expired = self.client.get("/api/me", headers=self.auth(self.token(expired=True)))
        malformed = self.client.get("/api/me", headers=self.auth("not-a-jwt"))
        invalid_role = self.client.get("/api/me", headers=self.auth(role="not-a-role"))
        self.assertEqual(missing.status_code, 401)
        self.assertEqual(expired.status_code, 401)
        self.assertEqual(malformed.status_code, 401)
        self.assertEqual(invalid_role.status_code, 401)

    @patch("core.auth.get_user_by_id")
    def test_inactive_user_and_database_role_control_authorization(self, get_user):
        get_user.return_value = {**self.user, "is_active": False}
        inactive = self.client.get("/api/learning-map", headers=self.auth())
        self.assertEqual(inactive.status_code, 401)
        get_user.return_value = {**self.user, "role": "teacher"}
        forbidden = self.client.get("/api/learning-map", headers=self.auth(role="student"))
        self.assertEqual(forbidden.status_code, 403)

    @patch("core.auth.get_user_by_id", return_value={"id": 42, "email": "x", "display_name": "x", "role": "student", "is_active": True})
    @patch("api.routes.get_or_create_suggested_assignment")
    def test_active_assignment_returns_safe_projection(self, get_assignment, _get_user):
        get_assignment.return_value = {"assignment_id": "a", "concept_id": "c", "question_text": "q", "hints_total": 0, "hints_revealed": 0}
        response = self.client.get("/api/assignments/active", headers=self.auth())
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("answer", response.json["assignment"])
        self.assertNotIn("check_payload", response.json["assignment"])
        self.assertNotIn("hints", response.json["assignment"])
        self.assertIn("hints_total", response.json["assignment"])
        get_assignment.assert_called_once_with(42, None)

    @patch("api.routes.get_session_summary", return_value=None)
    @patch("api.routes.continue_practice_session", return_value={
        "assignment": None,
        "session": {"ended": True, "end_reason": "mastery", "id": "00000000-0000-0000-0000-000000000002", "summary": None},
    })
    @patch("core.auth.get_user_by_id", return_value={"id": 42, "email": "x", "display_name": "x", "role": "student", "is_active": True})
    def test_ended_session_returns_200_and_starts_new_only_on_continue(self, _get_user, continue_session, summary):
        response = self.client.get("/api/assignments/active?continue=true", headers=self.auth())
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json["assignment"])
        self.assertTrue(response.json["session"]["ended"])
        continue_session.assert_called_once_with(42, None)
        summary.assert_called_once()

    @patch("api.routes.get_session_summary", return_value=None)
    @patch("core.auth.get_user_by_id", return_value={"id": 42, "email": "x", "display_name": "x", "role": "student", "is_active": True})
    def test_session_summary_does_not_leak_other_users_session(self, _get_user, summary):
        response = self.client.get("/api/sessions/00000000-0000-0000-0000-000000000002/summary", headers=self.auth())
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json["error"]["code"], "SESSION_NOT_FOUND")

    @patch("core.auth.get_user_by_id", return_value={"id": 42, "email": "x", "display_name": "x", "role": "student", "is_active": True})
    @patch("api.routes.get_hint")
    def test_hint_endpoint_returns_only_one_server_revealed_hint(self, get_hint, _get_user):
        get_hint.return_value = {"hint": "Collect the like terms.", "hints_revealed": 1, "hints_total": 3}
        assignment_id = "00000000-0000-0000-0000-000000000001"
        response = self.client.post(f"/api/assignments/{assignment_id}/hint", headers=self.auth())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["hint"]["hints_revealed"], 1)
        self.assertNotIn("solution", response.json)
        get_hint.assert_called_once_with(42, assignment_id)

    @patch("core.auth.get_user_by_id", return_value={"id": 42, "email": "x", "display_name": "x", "role": "student", "is_active": True})
    @patch("api.routes.get_hint", side_effect=HintLimitError())
    def test_hint_endpoint_uses_409_when_hints_are_exhausted(self, _get_hint, _get_user):
        response = self.client.post(
            "/api/assignments/00000000-0000-0000-0000-000000000001/hint",
            headers=self.auth(),
        )
        self.assertEqual(response.status_code, 409)

    @patch("core.auth.get_user_by_id", return_value={"id": 42, "email": "x", "display_name": "x", "role": "student", "is_active": True})
    @patch("api.routes.get_hint", side_effect=LookupError())
    def test_hint_endpoint_uses_404_for_non_owned_or_inactive_assignment(self, _get_hint, _get_user):
        response = self.client.post(
            "/api/assignments/00000000-0000-0000-0000-000000000001/hint",
            headers=self.auth(),
        )
        self.assertEqual(response.status_code, 404)

    @patch("core.auth.get_user_by_id", return_value={"id": 42, "email": "x", "display_name": "x", "role": "student", "is_active": True})
    @patch("api.routes.submit_answer")
    def test_answer_uses_service_and_returns_authoritative_result(self, submit, _get_user):
        submit.return_value = {
            "interaction_id": 9, "assignment_id": "00000000-0000-0000-0000-000000000001",
            "concept_id": "c9.poly.intro", "correct": True, "mastery_before": .3,
            "mastery_after": .8, "predicted_p_correct": .44, "action": "PRACTICE",
            "next_difficulty": "medium",
        }
        assignment_id = "00000000-0000-0000-0000-000000000001"
        response = self.client.post(f"/api/assignments/{assignment_id}/answer", headers=self.auth(), json={"answer": "4"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["result"]["estimated_understanding_after"], .8)
        self.assertNotIn("check_payload", response.json["result"])
        submit.assert_called_once()

    @patch("core.auth.get_user_by_id", return_value={"id": 42, "email": "x", "display_name": "x", "role": "student", "is_active": True})
    @patch("api.routes.submit_answer")
    def test_client_grading_fields_rejected_and_duplicate_maps_safely(self, submit, _get_user):
        assignment_id = "00000000-0000-0000-0000-000000000001"
        bad = self.client.post(f"/api/assignments/{assignment_id}/answer", headers=self.auth(), json={"answer": "4", "correct": True})
        self.assertEqual(bad.status_code, 400)
        submit.assert_not_called()
        submit.side_effect = LookupError("assignment unavailable")
        duplicate = self.client.post(f"/api/assignments/{assignment_id}/answer", headers=self.auth(), json={"answer": "4"})
        self.assertEqual(duplicate.status_code, 404)

    @patch("core.auth.get_user_by_id", return_value={"id": 42, "email": "x", "display_name": "x", "role": "student", "is_active": True})
    @patch("api.routes.get_learning_map", return_value=[])
    @patch("api.routes.get_progress", return_value={"concepts": [], "recent_activity": []})
    def test_map_and_progress_are_scoped_to_authenticated_user(self, get_progress, get_map, _get_user):
        self.client.get("/api/learning-map", headers=self.auth())
        response = self.client.get("/api/progress?limit=5", headers=self.auth())
        get_map.assert_called_once_with(42)
        get_progress.assert_called_once_with(42, 5)
        self.assertEqual(response.status_code, 200)

    def test_legacy_insecure_endpoints_are_gone(self):
        for method, path in (("get", "/api/state"), ("post", "/api/answer"), ("post", "/api/reset"), ("get", "/api/students")):
            response = getattr(self.client, method)(path)
            self.assertEqual(response.status_code, 410, path)


if __name__ == "__main__":
    unittest.main()
