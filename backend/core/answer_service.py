
from __future__ import annotations

from core.bkt import bkt_update, predict_correct
from core.db import connection
from core.grading import grade_answer
from core.policy import choose_action

from core.repository import (
    lock_student,
    get_assignment_for_grading_in_transaction,
    get_bkt_parameters_in_transaction,
    get_current_mastery_in_transaction,
    get_recent_responses_in_transaction,
    insert_interaction_in_transaction,
    mark_assignment_answered_in_transaction,
    upsert_mastery_state_in_transaction,
)


def submit_answer(
    *,
    user_id: int,
    assignment_id: str,
    student_answer: str,
    response_time_ms: int | None = None,
    hints_used: int = 0,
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

        response = int(correct)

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

        # -------------------------------------------------
        # 6. Retrieve current mastery
        # -------------------------------------------------

        mastery_before = get_current_mastery_in_transaction(
            conn,
            user_id,
            assignment["concept_id"],
            p_l0,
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
            p_t,
            p_g,
            p_s,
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
            response_time_ms=response_time_ms,
            hints_used=hints_used,
        )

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

    return {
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
    }
