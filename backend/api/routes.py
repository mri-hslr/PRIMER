from __future__ import annotations

import logging
import re
from uuid import UUID

from flask import Blueprint, jsonify, request
from psycopg import Error as PsycopgError
from psycopg.errors import UniqueViolation
from werkzeug.security import check_password_hash, generate_password_hash

from core.auth import generate_token, require_auth, validate_jwt_config
from core.repository import HintLimitError, create_student_user, get_user_by_email, get_session_summary
from core.service import get_hint, get_learning_map, get_or_create_suggested_assignment, continue_practice_session, get_progress, submit_answer
from core.llm import client as tutor_client

api_bp = Blueprint("api", __name__)


def _error(code: str, message: str, status: int):
    return jsonify({"error": {"code": code, "message": message}}), status


def _public_user(user: dict) -> dict:
    return {
        "id": int(user["id"]),
        "email": user["email"],
        "display_name": user["display_name"],
        "role": user["role"],
    }


def _auth_response(user: dict, status: int = 200):
    return jsonify({"token": generate_token(user["id"], user["role"]), "user": _public_user(user)}), status


@api_bp.post("/api/register")
def register():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return _error("INVALID_REQUEST", "A JSON request body is required.", 400)
    # Keep username as a compatibility alias for existing clients.
    email = data.get("email", data.get("username"))
    password = data.get("password")
    display_name = data.get("display_name")
    if not isinstance(email, str) or not isinstance(password, str):
        return _error("INVALID_REQUEST", "Email and password are required.", 400)
    email = email.strip().lower()
    if len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        return _error("INVALID_EMAIL", "Enter a valid email address.", 400)
    if not 8 <= len(password) <= 1024:
        return _error("INVALID_PASSWORD", "Password must be between 8 and 1024 characters.", 400)
    if display_name is None:
        display_name = email.split("@", 1)[0]
    if not isinstance(display_name, str) or not display_name.strip() or len(display_name.strip()) > 80:
        return _error("INVALID_DISPLAY_NAME", "Display name must be between 1 and 80 characters.", 400)
    try:
        validate_jwt_config()
        user = create_student_user(email, display_name.strip(), generate_password_hash(password))
        return _auth_response(user, 201)
    except UniqueViolation:
        return _error("EMAIL_ALREADY_EXISTS", "An account with this email already exists.", 409)
    except RuntimeError:
        logging.exception("Registration configuration failure")
        return _error("SERVICE_UNAVAILABLE", "Registration is temporarily unavailable.", 503)
    except Exception:
        logging.exception("Registration failed")
        return _error("INTERNAL_ERROR", "Unable to create the account.", 500)


@api_bp.post("/api/login")
def login():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return _error("INVALID_REQUEST", "A JSON request body is required.", 400)
    email = data.get("email", data.get("username"))
    password = data.get("password")
    if not isinstance(email, str) or not isinstance(password, str):
        return _error("INVALID_CREDENTIALS", "Email or password is incorrect.", 401)
    email = email.strip().lower()
    if not email or len(email) > 254 or not password or len(password) > 1024:
        return _error("INVALID_CREDENTIALS", "Email or password is incorrect.", 401)
    try:
        validate_jwt_config()
        user = get_user_by_email(email)
    except Exception:
        logging.exception("Login lookup failed")
        return _error("SERVICE_UNAVAILABLE", "Login is temporarily unavailable.", 503)
    if not user or not user["is_active"] or not check_password_hash(user["password_hash"], password):
        return _error("INVALID_CREDENTIALS", "Email or password is incorrect.", 401)
    return _auth_response(user)


@api_bp.get("/api/me")
@require_auth
def me(user):
    return jsonify({"user": _public_user(user)})


@api_bp.get("/api/assignments/active")
@require_auth(roles=("student",))
def active_assignment(user):
    try:
        preferred_concept = request.args.get("concept_id")
        if preferred_concept is not None and (not preferred_concept.strip() or len(preferred_concept) > 120):
            return _error("INVALID_CONCEPT", "The selected concept identifier is invalid.", 400)
        continue_session = request.args.get("continue", "false").lower() == "true"
        assignment = (
            continue_practice_session(user["id"], preferred_concept)
            if continue_session else get_or_create_suggested_assignment(user["id"], preferred_concept)
        )
        if "session" in assignment:
            if assignment["session"].get("id"):
                assignment["session"]["summary"] = get_session_summary(user["id"], assignment["session"]["id"])
            return jsonify(assignment)
        return jsonify({"assignment": assignment})
    except LookupError:
        return _error("NO_ELIGIBLE_ASSIGNMENT", "No eligible questions are currently available.", 404)
    except (PsycopgError, RuntimeError):
        logging.exception("Active assignment lookup failed")
        return _error("SERVICE_UNAVAILABLE", "Assignments are temporarily unavailable.", 503)
    except Exception:
        logging.exception("Active assignment lookup failed")
        return _error("INTERNAL_ERROR", "Unable to load an assignment.", 500)


@api_bp.post("/api/assignments/<assignment_id>/hint")
@require_auth(roles=("student",))
def assignment_hint(user, assignment_id: str):
    try:
        assignment_id = str(UUID(assignment_id))
    except (ValueError, AttributeError):
        return _error("INVALID_ASSIGNMENT_ID", "The assignment identifier is invalid.", 400)
    try:
        return jsonify({"hint": get_hint(int(user["id"]), assignment_id)})
    except LookupError:
        return _error("ASSIGNMENT_UNAVAILABLE", "The assignment is unavailable or has already been answered.", 404)
    except HintLimitError:
        return _error("NO_HINTS_REMAINING", "There are no more hints for this question.", 409)
    except (PsycopgError, RuntimeError):
        logging.exception("Hint request failed")
        return _error("SERVICE_UNAVAILABLE", "Hints are temporarily unavailable.", 503)
    except Exception:
        logging.exception("Hint request failed")
        return _error("INTERNAL_ERROR", "Unable to load a hint.", 500)


@api_bp.post("/api/assignments/<assignment_id>/answer")
@require_auth(roles=("student",))
def answer_assignment(user, assignment_id: str):
    try:
        assignment_id = str(UUID(assignment_id))
    except (ValueError, AttributeError):
        return _error("INVALID_ASSIGNMENT_ID", "The assignment identifier is invalid.", 400)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return _error("INVALID_REQUEST", "A JSON request body is required.", 400)
    forbidden = {"correct", "correct_answer", "question", "question_id", "mastery", "role", "check_payload"}
    if forbidden.intersection(data):
        return _error("CLIENT_AUTHORITY_FORBIDDEN", "Grading and learner state are determined by the server.", 400)
    answer_text = data.get("answer")
    if not isinstance(answer_text, str) or not answer_text.strip() or len(answer_text) > 4096:
        return _error("INVALID_ANSWER", "Answer must contain between 1 and 4096 characters.", 400)
    response_time_ms = data.get("response_time_ms")
    hints_used = data.get("hints_used", 0)
    # These legacy client fields are retained for comparison only. The service
    # uses server-side hint and timing data for every adaptive decision.
    try:
        result = submit_answer(
            user_id=int(user["id"]),
            assignment_id=assignment_id,
            student_answer=answer_text,
            response_time_ms=response_time_ms,
            hints_used=hints_used,
        )
        return jsonify({"result": {
            "interaction_id": result["interaction_id"],
            "assignment_id": result["assignment_id"],
            "concept_id": result["concept_id"],
            "correct": result["correct"],
            "estimated_understanding_before": result["mastery_before"],
            "estimated_understanding_after": result["mastery_after"],
            "predicted_probability_correct": result["predicted_p_correct"],
            "action": result["action"],
            "next_difficulty": result["next_difficulty"],
            "hints_used": result.get("hints_used"),
            "response_time_ms": result.get("response_time_ms"),
            "update_weight": result.get("update_weight"),
            "low_confidence": result.get("low_confidence", False),
            "remediation": result.get("remediation"),
        }})
    except LookupError:
        return _error("ASSIGNMENT_UNAVAILABLE", "The assignment is unavailable or has already been answered.", 404)
    except ValueError:
        logging.exception("Answer service rejected stored assignment data")
        return _error("ASSIGNMENT_INVALID", "This assignment cannot be graded.", 422)
    except (PsycopgError, RuntimeError):
        logging.exception("Answer submission failed")
        return _error("SERVICE_UNAVAILABLE", "Answer submission is temporarily unavailable.", 503)
    except Exception:
        logging.exception("Answer submission failed")
        return _error("INTERNAL_ERROR", "Unable to submit this answer.", 500)


@api_bp.get("/api/learning-map")
@require_auth(roles=("student",))
def learning_map(user):
    try:
        return jsonify({"concepts": get_learning_map(user["id"])})
    except (PsycopgError, RuntimeError):
        logging.exception("Learning map lookup failed")
        return _error("SERVICE_UNAVAILABLE", "The learning map is temporarily unavailable.", 503)
    except Exception:
        logging.exception("Learning map lookup failed")
        return _error("INTERNAL_ERROR", "Unable to load the learning map.", 500)


@api_bp.get("/api/progress")
@require_auth(roles=("student",))
def progress(user):
    raw_limit = request.args.get("limit", "10")
    try:
        limit = int(raw_limit)
        if not 1 <= limit <= 50:
            raise ValueError
    except ValueError:
        return _error("INVALID_LIMIT", "limit must be an integer between 1 and 50.", 400)
    try:
        return jsonify(get_progress(user["id"], limit))
    except (PsycopgError, RuntimeError):
        logging.exception("Progress lookup failed")
        return _error("SERVICE_UNAVAILABLE", "Progress is temporarily unavailable.", 503)
    except Exception:
        logging.exception("Progress lookup failed")
        return _error("INTERNAL_ERROR", "Unable to load progress.", 500)


@api_bp.get("/api/sessions/<session_id>/summary")
@require_auth(roles=("student",))
def session_summary(user, session_id):
    try:
        summary = get_session_summary(user["id"], session_id)
    except ValueError:
        return _error("INVALID_SESSION_ID", "The session identifier is invalid.", 400)
    except (PsycopgError, RuntimeError):
        logging.exception("Session summary lookup failed")
        return _error("SERVICE_UNAVAILABLE", "The session summary is temporarily unavailable.", 503)
    if summary is None:
        return _error("SESSION_NOT_FOUND", "Session summary not found.", 404)
    return jsonify(summary)


@api_bp.post("/api/sessions/end")
@require_auth(roles=("student",))
def end_session(user):
    try:
        from core.learning import end_current_session
        summary = end_current_session(user["id"])
        return jsonify({"summary": summary})
    except LookupError:
        return _error("SESSION_NOT_FOUND", "There is no active session to end.", 404)
    except Exception:
        logging.exception("Session close failed")
        return _error("SERVICE_UNAVAILABLE", "The session could not be ended right now.", 503)


@api_bp.post("/api/chat")
@require_auth(roles=("student",))
def tutor_chat(user):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return _error("INVALID_REQUEST", "A JSON request body is required.", 400)
    message = data.get("message")
    concept_id = data.get("concept_id")
    if not isinstance(message, str) or not message.strip() or len(message) > 4000:
        return _error("INVALID_MESSAGE", "Message must contain between 1 and 4000 characters.", 400)
    if concept_id is not None and not isinstance(concept_id, str):
        return _error("INVALID_CONCEPT", "concept_id must be a string.", 400)
    try:
        if concept_id:
            concepts = get_learning_map(user["id"])
            if not any(item["concept_id"] == concept_id for item in concepts):
                return _error("CONCEPT_NOT_FOUND", "That concept is not available in your learning map.", 404)
        from core.agent import chat
        result = chat(int(user["id"]), message.strip(), tutor_client)
        return jsonify({"reply": result["reply"], "concept_id": concept_id,
                        "suggested_action": result.get("suggested_action")})
    except RuntimeError as exc:
        if str(exc) == "RATE_LIMITED":
            return _error("RATE_LIMITED", "Please wait a few minutes before chatting again.", 429)
        logging.exception("Tutor response generation failed")
        return _error("TUTOR_UNAVAILABLE", "The tutor could not respond right now. Try again.", 503)
    except Exception:
        logging.exception("Tutor response generation failed")
        return _error("TUTOR_UNAVAILABLE", "The tutor could not respond right now. Try again.", 503)


# Explicitly retire routes that exposed or trusted private grading data.
@api_bp.route("/api/state", methods=["GET"])
@api_bp.route("/api/answer", methods=["POST"])
@api_bp.route("/api/reset", methods=["POST"])
@api_bp.route("/api/students", methods=["GET"])
def retired_legacy_endpoint():
    return _error("GONE", "This endpoint has been retired. Use the authenticated assignment API.", 410)
