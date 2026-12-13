
from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable

from config import TUTOR_CONFIG
from core.adaptive_signals import calculate_update_weight, response_time_ms as measure_response_time
from core.bkt import bkt_update, predict_correct
from core.db import connection
from core.grading import grade_answer
from core.misconceptions import match_misconception, remediation_for_tag
from core.policy import choose_action
from core.learner_speed import estimate_learning_multiplier
from core.bkt_parameters import BKT_MODEL

from core.repository import (
    lock_student,
    get_assignment_for_grading_in_transaction,
    get_bkt_parameters_in_transaction,
    get_current_mastery_in_transaction,
    get_recent_responses_in_transaction,
    get_recent_response_times_in_transaction,
    get_recent_misconception_history_in_transaction,
    insert_interaction_in_transaction,
    mark_assignment_answered_in_transaction,
    upsert_mastery_state_in_transaction,
    get_student_profile_in_transaction,
    get_learning_speed_history_in_transaction,
    upsert_student_profile_in_transaction,
    get_prerequisite_mastery_in_transaction,
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def submit_answer(
    *,
    user_id: int,
    assignment_id: str,
    student_answer: str,
    response_time_ms: int | None = None,
    hints_used: int = 0,
    clock: Callable[[], datetime] | None = None,
) -> dict:
    """
    Grade an answer, update BKT mastery, and persist the interaction.

    All database operations happen inside one transaction.

    The LLM is deliberately not called here. Feedback generation
    happens separately, after this function successfully commits.
    """

    # -----------------------------------------------------
    # 1. Validate basic request data
    # -----------------------------------------------------

    if not isinstance(student_answer, str):
        raise ValueError("student_answer must be a string")

    student_answer = student_answer.strip()

    if not student_answer:
        raise ValueError("student_answer cannot be empty")

    # -----------------------------------------------------
    # 2. Begin one atomic database transaction
    # -----------------------------------------------------

    with connection() as conn:

        # Serialize operations for this student.
        user_id = lock_student(conn, user_id)

        # -------------------------------------------------
        # 3. Fetch active assignment and private grading data
        # -------------------------------------------------

        assignment = get_assignment_for_grading_in_transaction(
            conn,
            user_id,
            assignment_id,
        )

        if assignment is None:
            raise LookupError(
                "Assignment not found, not owned by student, "
                "or already answered."
            )

        check_payload = assignment["check_payload"]

        if not isinstance(check_payload, dict):
            raise ValueError(
                "Invalid grading payload stored for this question."
            )

        # -------------------------------------------------
        # 4. Deterministic grading
        # -------------------------------------------------

        correct = grade_answer(
            student_answer,
            check_payload,
        )
        misconception = (
            match_misconception(
                student_answer,
                assignment.get("wrong_options"),
                check_payload,
            )
            if not correct else None
        )
        remediation = None
        if misconception:
            previous_misconceptions = get_recent_misconception_history_in_transaction(
                conn,
                user_id,
                assignment["concept_id"],
                limit=max(0, TUTOR_CONFIG.misconception_window - 1),
            )
            remediation = remediation_for_tag(
                misconception, previous_misconceptions, TUTOR_CONFIG
            )

        response = int(correct)

        # Client telemetry is retained only for comparison. Adaptation uses
        # the server-side hint counter and the server's assignment timestamp.
        client_hints_used = (
            hints_used if isinstance(hints_used, int) and not isinstance(hints_used, bool) and 0 <= hints_used <= 32767 else None
        )
        client_response_time_ms = (
            response_time_ms
            if isinstance(response_time_ms, int) and not isinstance(response_time_ms, bool) and 0 <= response_time_ms <= 2_147_483_647
            else None
        )
        server_hints_used = max(0, int(assignment.get("hints_revealed") or 0))
        now = clock() if clock is not None else _utc_now()
        measured_response_ms = measure_response_time(
            assignment.get("first_served_at"), now, TUTOR_CONFIG.max_valid_response_ms
        )
        recent_times = (
            get_recent_response_times_in_transaction(conn, user_id, limit=TUTOR_CONFIG.time_history_limit)
            if measured_response_ms is not None else []
        )
        update_weight, low_confidence = calculate_update_weight(
            server_hints_used,
            measured_response_ms,
            recent_times,
            hint_weights=TUTOR_CONFIG.hint_weights,
            use_time_signals=TUTOR_CONFIG.use_time_signals,
            fallback_median_ms=TUTOR_CONFIG.fallback_response_median_ms,
            fast_floor_ms=TUTOR_CONFIG.fast_response_floor_ms,
            fast_median_fraction=TUTOR_CONFIG.fast_response_median_fraction,
            fast_correct_weight=TUTOR_CONFIG.fast_correct_weight,
            slow_floor_ms=TUTOR_CONFIG.slow_response_floor_ms,
            slow_median_multiple=TUTOR_CONFIG.slow_response_median_multiple,
            slow_correct_weight=TUTOR_CONFIG.slow_correct_weight,
            correct=correct,
        )

        # -------------------------------------------------
        # 5. Retrieve BKT parameters
        # -------------------------------------------------

        parameters = get_bkt_parameters_in_transaction(
            conn,
            assignment["concept_id"],
        )

        p_l0 = parameters["p_l0"]
        p_t = parameters["p_t"]
        p_g = parameters["p_g"]
        p_s = parameters["p_s"]
        profile = get_student_profile_in_transaction(conn, user_id)
        learn_mult = float(profile["learn_mult"])

        # -------------------------------------------------
        # 6. Retrieve current mastery
        # -------------------------------------------------

        mastery_before = get_current_mastery_in_transaction(
            conn,
            user_id,
            assignment["concept_id"],
            p_l0,
        )
        prerequisite_mastery = get_prerequisite_mastery_in_transaction(
            conn, user_id, assignment["concept_id"], now=now,
        )

        # -------------------------------------------------
        # 7. Predict probability BEFORE observing response
        # -------------------------------------------------

        predicted_p_correct = predict_correct(
            mastery_before,
            p_g,
            p_s,
        )

        # -------------------------------------------------
        # 8. Update mastery AFTER observing response
        # -------------------------------------------------

        mastery_after = bkt_update(
            mastery_before,
            response,
            min(0.95, p_t * learn_mult),
            p_g,
            p_s,
            weight=update_weight,
        )

        # -------------------------------------------------
        # 9. Retrieve recent history and include current answer
        # -------------------------------------------------

        recent_responses = get_recent_responses_in_transaction(
            conn,
            user_id,
            assignment["concept_id"],
            limit=4,
        )

        recent_responses.append(response)

        # -------------------------------------------------
        # 10. Choose the next learning action
        # -------------------------------------------------

        action, next_difficulty = choose_action(
            mastery_after,
            recent_responses,
        )

        # -------------------------------------------------
        # 11. Persist interaction
        # -------------------------------------------------

        interaction_id = insert_interaction_in_transaction(
            conn,
            user_id=user_id,
            concept_id=assignment["concept_id"],
            question_id=assignment["question_id"],
            question_external_id=assignment["external_id"],
            assignment_id=assignment["assignment_id"],
            question_text=assignment["question_text"],
            student_answer=student_answer,
            response=response,
            correct=correct,
            difficulty=assignment["difficulty"],
            predicted_p_correct=predicted_p_correct,
            mastery_before=mastery_before,
            mastery_after=mastery_after,
            action=action,
            response_time_ms=measured_response_ms,
            hints_used=server_hints_used,
            client_response_time_ms=client_response_time_ms,
            client_hints_used=client_hints_used,
            server_timing_valid=measured_response_ms is not None,
            update_weight=update_weight,
            low_confidence=low_confidence,
            misconception=misconception,
            learn_mult=learn_mult,
            features={"mastery": prerequisite_mastery, "action": action,
                      "reason_code": "BKT_ACTION", "hints_used": server_hints_used,
                      "response_time_ms": measured_response_ms, "learn_mult": learn_mult,
                      "session_id": str(assignment["session_id"]) if assignment.get("session_id") else None},
            session_id=str(assignment["session_id"]) if assignment.get("session_id") else None,
        )

        speed_history = get_learning_speed_history_in_transaction(conn, user_id, TUTOR_CONFIG.learn_history_limit)
        speed, n_obs = estimate_learning_multiplier(
            speed_history, BKT_MODEL.global_parameters.as_record(),
            prior_sigma=TUTOR_CONFIG.learn_prior_sigma,
            grid_size=TUTOR_CONFIG.learn_grid_size,
            minimum=TUTOR_CONFIG.learn_min_interactions,
            lower=TUTOR_CONFIG.learn_mult_min,
            upper=TUTOR_CONFIG.learn_mult_max,
        )
        upsert_student_profile_in_transaction(conn, user_id, speed, n_obs)

        # Keep a canonical student-KC state alongside immutable interaction
        # history. This update shares the same transaction and rollback scope.
        upsert_mastery_state_in_transaction(
            conn,
            user_id,
            assignment["concept_id"],
            mastery_after,
        )

        # -------------------------------------------------
        # 12. Mark assignment answered
        # -------------------------------------------------

        mark_assignment_answered_in_transaction(
            conn,
            user_id,
            assignment["assignment_id"],
        )

        # Exiting the connection context commits the transaction.

    # -----------------------------------------------------
    # 13. Return safe result AFTER successful commit
    # -----------------------------------------------------

    result = {
        "interaction_id": interaction_id,
        "assignment_id": assignment["assignment_id"],
        "concept_id": assignment["concept_id"],
        "correct": correct,
        "response": response,
        "predicted_p_correct": predicted_p_correct,
        "mastery_before": mastery_before,
        "mastery_after": mastery_after,
        "action": action,
        "next_difficulty": next_difficulty,
        "hints_used": server_hints_used,
        "response_time_ms": measured_response_ms,
        "update_weight": update_weight,
        "low_confidence": low_confidence,
        "misconception": misconception,
    }
    if remediation:
        result["remediation"] = remediation
    return result
