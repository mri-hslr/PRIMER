
from __future__ import annotations

import math
from typing import Optional
from uuid import UUID

from psycopg import Connection
from psycopg.rows import dict_row

from core.db import connection
from core.bkt_parameters import BKT_MODEL


# ---------------------------------------------------------
# INPUT NORMALISATION
# ---------------------------------------------------------

def _normalise_user_id(user_id: int | str) -> int:
    try:
        value = int(user_id)
    except (TypeError, ValueError):
        raise ValueError("user_id must be a valid integer")

    if value <= 0:
        raise ValueError("user_id must be positive")

    return value


def _normalise_uuid(value: str) -> str:
    try:
        return str(UUID(str(value)))
    except (TypeError, ValueError, AttributeError):
        raise ValueError("Invalid assignment UUID")


def _normalise_difficulty(value: int | str) -> int:
    if isinstance(value, bool):
        raise ValueError("target_difficulty must be an integer")

    try:
        difficulty = int(value)
    except (TypeError, ValueError):
        raise ValueError("target_difficulty must be an integer")

    if not 0 <= difficulty <= 100:
        raise ValueError("target_difficulty must be between 0 and 100")

    return difficulty


# ---------------------------------------------------------
# STUDENT-LEVEL LOCK
# ---------------------------------------------------------

def lock_student(conn: Connection, user_id: int | str) -> int:
    """
    Acquire a transaction-scoped lock for one student.

    All operations that create or submit assignments for this
    student must use this same lock key.
    """
    user_id = _normalise_user_id(user_id)

    with conn.cursor() as cur:
        cur.execute(
            "SELECT pg_advisory_xact_lock(%s::bigint)",
            (user_id,),
        )

    return user_id


# ---------------------------------------------------------
# SAFE FRONTEND PAYLOAD
# ---------------------------------------------------------

def _safe_assignment(row: dict) -> dict:
    """Return assignment data without answer or grading payload."""
    return {
        "assignment_id": str(row["assignment_id"]),
        "question_id": str(row["question_id"]),
        "external_id": row["external_id"],
        "concept_id": row["concept_id"],
        "difficulty": row["difficulty"],
        "question_text": row["question_text"],
        "hints": row["hints"],
    }


def get_user_by_id(user_id: int | str) -> Optional[dict]:
    """Return public account fields plus status for authentication checks."""
    user_id = _normalise_user_id(user_id)
    with connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                SELECT id, email, display_name, role, is_active
                FROM users
                WHERE id = %s
                """,
                (user_id,),
            )
            return cur.fetchone()


def get_user_by_email(email: str) -> Optional[dict]:
    with connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                SELECT id, email, display_name, password_hash, role, is_active
                FROM users
                WHERE lower(email) = lower(%s)
                """,
                (email,),
            )
            return cur.fetchone()


def create_student_user(email: str, display_name: str, password_hash: str) -> dict:
    with connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                INSERT INTO users (email, display_name, password_hash, role)
                VALUES (%s, %s, %s, 'student')
                RETURNING id, email, display_name, role, is_active
                """,
                (email, display_name, password_hash),
            )
            return cur.fetchone()


def _ensure_mastery_states_in_transaction(conn: Connection, user_id: int) -> None:
    """Create missing student-KC priors once; existing mastery is never reset."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT s.concept_id,
                   (SELECT i.mastery_after
                    FROM interactions i
                    WHERE i.user_id = %s
                      AND i.concept_id = s.concept_id
                      AND i.mastery_after IS NOT NULL
                    ORDER BY i.answered_at DESC, i.id DESC
                    LIMIT 1) AS legacy_mastery
            FROM skills s
            WHERE s.is_active = TRUE
            ORDER BY s.sort_order
            """,
            (user_id,),
        )
        concepts = cur.fetchall()
        if concepts:
            cur.executemany(
                """
                INSERT INTO mastery_state (user_id, concept_id, p_known, initialized_from)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (user_id, concept_id) DO NOTHING
                """,
                [
                    (
                        user_id,
                        row[0],
                        row[1] if row[1] is not None else BKT_MODEL.parameters_for(row[0]).l0,
                        "history_replay" if row[1] is not None else "bkt_prior",
                    )
                    for row in concepts
                ],
            )


def get_learning_records_in_transaction(conn: Connection, user_id: int | str) -> list[dict]:
    """Fetch the learner's concept graph, canonical mastery, and response history."""
    user_id = _normalise_user_id(user_id)
    _ensure_mastery_states_in_transaction(conn, user_id)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT
                s.concept_id,
                s.name,
                s.description,
                s.sort_order,
                COALESCE(
                    array_agg(sp.prerequisite_concept_id)
                    FILTER (WHERE sp.prerequisite_concept_id IS NOT NULL),
                    ARRAY[]::text[]
                ) AS prerequisites,
                COALESCE(stats.interaction_count, 0) AS interaction_count,
                COALESCE(stats.correct_count, 0) AS correct_count,
                COALESCE(ms.p_known, stats.mastery_after) AS mastery_after,
                COALESCE(stats.recent_responses, ARRAY[]::smallint[]) AS recent_responses,
                params.p_l0 AS prior_mastery,
                stats.last_activity_at
            FROM skills s
            LEFT JOIN skill_prerequisites sp
                ON sp.concept_id = s.concept_id
            LEFT JOIN LATERAL (
                SELECT
                    COUNT(*)::integer AS interaction_count,
                    COUNT(*) FILTER (WHERE i.response = 1)::integer AS correct_count,
                    (ARRAY_AGG(i.mastery_after ORDER BY i.answered_at DESC, i.id DESC)
                        FILTER (WHERE i.mastery_after IS NOT NULL))[1] AS mastery_after,
                    (SELECT ARRAY_AGG(recent.response ORDER BY recent.answered_at, recent.id)
                     FROM (
                         SELECT i2.response, i2.answered_at, i2.id
                         FROM interactions i2
                         WHERE i2.user_id = %s AND i2.concept_id = s.concept_id
                         ORDER BY i2.answered_at DESC, i2.id DESC
                         LIMIT 2
                     ) recent) AS recent_responses,
                    MAX(i.answered_at) AS last_activity_at
                FROM interactions i
                WHERE i.user_id = %s AND i.concept_id = s.concept_id
            ) stats ON TRUE
            LEFT JOIN mastery_state ms
                ON ms.user_id = %s AND ms.concept_id = s.concept_id
            LEFT JOIN LATERAL (
                SELECT p_l0
                FROM bkt_parameters bp
                WHERE bp.concept_id = s.concept_id AND bp.is_active = TRUE
                ORDER BY bp.created_at DESC, bp.id DESC
                LIMIT 1
            ) params ON TRUE
            WHERE s.is_active = TRUE
            GROUP BY s.concept_id, stats.interaction_count, stats.correct_count,
                stats.mastery_after, stats.recent_responses, params.p_l0,
                stats.last_activity_at, ms.p_known
            ORDER BY s.sort_order
            """,
            (user_id, user_id, user_id),
        )
        return cur.fetchall()


def get_recent_activity(user_id: int | str, limit: int = 10) -> list[dict]:
    user_id = _normalise_user_id(user_id)
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 50:
        raise ValueError("limit must be between 1 and 50")
    with connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                SELECT i.concept_id, s.name AS concept_name, i.correct,
                       i.mastery_after, i.answered_at
                FROM interactions i
                JOIN skills s ON s.concept_id = i.concept_id
                WHERE i.user_id = %s
                ORDER BY i.answered_at DESC, i.id DESC
                LIMIT %s
                """,
                (user_id, limit),
            )
            return cur.fetchall()


def get_active_assignment_in_transaction(conn: Connection, user_id: int | str) -> Optional[dict]:
    user_id = _normalise_user_id(user_id)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT a.id AS assignment_id, q.id AS question_id, q.external_id,
                   a.concept_id, a.difficulty, q.question_text, q.hints
            FROM question_assignments a
            JOIN polynomial_questions q ON q.id = a.question_id
            WHERE a.user_id = %s AND a.status = 'active'
            LIMIT 1
            """,
            (user_id,),
        )
        row = cur.fetchone()
    return _safe_assignment(row) if row else None


# ---------------------------------------------------------
# CONNECTION-AWARE ASSIGNMENT CREATION
# ---------------------------------------------------------

def get_or_create_active_assignment_in_transaction(
    conn: Connection,
    user_id: int | str,
    concept_id: str,
    target_difficulty: int | str,
) -> dict:
    """
    Get the student's active assignment or create one.

    The caller owns the transaction. This function does not
    open, commit, or close a database connection.
    """
    user_id = lock_student(conn, user_id)

    if not isinstance(concept_id, str) or not concept_id.strip():
        raise ValueError("concept_id is required")

    concept_id = concept_id.strip()
    target_difficulty = _normalise_difficulty(target_difficulty)

    with conn.cursor(row_factory=dict_row) as cur:

        # An existing active assignment takes priority.
        cur.execute(
            """
            SELECT
                a.id AS assignment_id,
                q.id AS question_id,
                q.external_id,
                a.concept_id,
                a.difficulty,
                q.question_text,
                q.hints
            FROM question_assignments a
            JOIN polynomial_questions q
                ON q.id = a.question_id
            WHERE a.user_id = %s
              AND a.status = 'active'
            LIMIT 1
            """,
            (user_id,),
        )

        existing = cur.fetchone()

        if existing is not None:
            return _safe_assignment(existing)

        # Prefer a question never assigned to this student.
        cur.execute(
            """
            SELECT
                q.id,
                q.external_id,
                q.concept_id,
                q.difficulty,
                q.question_text,
                q.hints
            FROM polynomial_questions q
            JOIN skills s
                ON s.concept_id = q.concept_id
            WHERE q.concept_id = %s
              AND q.is_active = TRUE
              AND q.is_probe = FALSE
              AND s.is_active = TRUE
              AND NOT EXISTS (
                  SELECT 1
                  FROM question_assignments previous
                  WHERE previous.user_id = %s
                    AND previous.question_id = q.id
              )
            ORDER BY
                ABS(q.difficulty - %s),
                random()
            LIMIT 1
            """,
            (concept_id, user_id, target_difficulty),
        )

        question = cur.fetchone()

        # If all eligible questions were previously assigned,
        # allow a repeat.
        if question is None:
            cur.execute(
                """
                SELECT
                    q.id,
                    q.external_id,
                    q.concept_id,
                    q.difficulty,
                    q.question_text,
                    q.hints
                FROM polynomial_questions q
                JOIN skills s
                    ON s.concept_id = q.concept_id
                WHERE q.concept_id = %s
                  AND q.is_active = TRUE
                  AND q.is_probe = FALSE
                  AND s.is_active = TRUE
                ORDER BY
                    ABS(q.difficulty - %s),
                    random()
                LIMIT 1
                """,
                (concept_id, target_difficulty),
            )

            question = cur.fetchone()

        if question is None:
            raise LookupError(
                f"No eligible questions found for concept '{concept_id}'."
            )

        cur.execute(
            """
            INSERT INTO question_assignments (
                user_id,
                question_id,
                concept_id,
                difficulty
            )
            VALUES (%s, %s, %s, %s)
            RETURNING id::text AS assignment_id
            """,
            (
                user_id,
                question["id"],
                question["concept_id"],
                question["difficulty"],
            ),
        )

        assignment = cur.fetchone()

        return {
            "assignment_id": assignment["assignment_id"],
            "question_id": str(question["id"]),
            "external_id": question["external_id"],
            "concept_id": question["concept_id"],
            "difficulty": question["difficulty"],
            "question_text": question["question_text"],
            "hints": question["hints"],
        }


# ---------------------------------------------------------
# CONNECTION-AWARE ASSIGNMENT FETCH FOR GRADING
# ---------------------------------------------------------

def get_assignment_for_grading_in_transaction(
    conn: Connection,
    user_id: int | str,
    assignment_id: str,
) -> Optional[dict]:
    """
    Fetch a student's active assignment and private grading data.

    FOR UPDATE locks the assignment row until the caller's
    transaction finishes.
    """
    user_id = _normalise_user_id(user_id)
    assignment_id = _normalise_uuid(assignment_id)

    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT
                a.id::text AS assignment_id,
                a.user_id,
                a.question_id::text AS question_id,
                a.concept_id,
                a.difficulty,
                a.status,
                q.external_id,
                q.question_text,
                q.answer,
                q.check_payload
            FROM question_assignments a
            JOIN polynomial_questions q
                ON q.id = a.question_id
            WHERE a.id = %s
              AND a.user_id = %s
              AND a.status = 'active'
            FOR UPDATE OF a
            """,
            (assignment_id, user_id),
        )

        return cur.fetchone()


# ---------------------------------------------------------
# COMPATIBILITY WRAPPERS
# ---------------------------------------------------------

def get_or_create_active_assignment(
    user_id: int | str,
    concept_id: str,
    target_difficulty: int,
) -> dict:
    """
    Legacy public interface.

    Opens its own transaction. New multi-step workflows should
    use get_or_create_active_assignment_in_transaction().
    """
    with connection() as conn:
        return get_or_create_active_assignment_in_transaction(
            conn,
            user_id,
            concept_id,
            target_difficulty,
        )


def get_assignment_for_grading(
    user_id: int | str,
    assignment_id: str,
) -> Optional[dict]:
    """
    Legacy public interface.

    New multi-step workflows should use
    get_assignment_for_grading_in_transaction().
    """
    with connection() as conn:
        return get_assignment_for_grading_in_transaction(
            conn,
            user_id,
            assignment_id,
        )


# ---------------------------------------------------------
# LEGACY QUESTION LOOKUP
# ---------------------------------------------------------

_PICK_SQL = """
    SELECT
        id::text AS id,
        concept_id,
        difficulty,
        question_text,
        answer
    FROM polynomial_questions
    WHERE concept_id = %s
      AND is_active = TRUE
      AND is_probe = FALSE
      AND (%s::uuid IS NULL OR id <> %s::uuid)
    ORDER BY ABS(difficulty - %s), random()
    LIMIT 1
"""


def pick_question(
    concept_id: str,
    target_difficulty: int,
    exclude_id: Optional[str] = None,
) -> Optional[dict]:
    """
    Legacy question lookup retained for existing questions.py.

    Do not use this function in the new assignment workflow.
    """
    with connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                _PICK_SQL,
                (
                    concept_id,
                    exclude_id,
                    exclude_id,
                    target_difficulty,
                ),
            )
            row = cur.fetchone()

            if row is None and exclude_id is not None:
                cur.execute(
                    _PICK_SQL,
                    (
                        concept_id,
                        None,
                        None,
                        target_difficulty,
                    ),
                )
                row = cur.fetchone()

            return row

# ---------------------------------------------------------
# BKT PARAMETER RETRIEVAL
# ---------------------------------------------------------

def get_bkt_parameters_in_transaction(
    conn: Connection,
    concept_id: str,
) -> dict:
    """Return artifact parameters, falling back from an unsynced DB row safely.

    The versioned server artifact is authoritative. The database row remains a
    versioned mirror and is accepted only when it exactly matches this model;
    stale/manual baseline rows cannot silently override the trained settings.
    """

    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT p_l0, p_t, p_g, p_s, source, fitted_on_n
            FROM bkt_parameters
            WHERE concept_id = %s
              AND is_active = TRUE
            ORDER BY created_at DESC, id DESC
            LIMIT 1
            """,
            (concept_id,),
        )

        row = cur.fetchone()

    configured = BKT_MODEL.parameters_for(concept_id).as_record()
    if (
        row is not None
        and row.get("source") == "fitted"
        and row.get("fitted_on_n") == BKT_MODEL.training_interactions
        and all(abs(float(row[key]) - value) <= 1e-12 for key, value in configured.items())
    ):
        return {key: float(row[key]) for key in configured}
    return configured


# ---------------------------------------------------------
# CURRENT LEARNER MASTERY
# ---------------------------------------------------------

def get_current_mastery_in_transaction(
    conn: Connection,
    user_id: int | str,
    concept_id: str,
    initial_mastery: float,
) -> float:
    """
    Return the latest persisted mastery for a student and concept.

    If the student has no previous interaction, use P(L0).
    """

    user_id = _normalise_user_id(user_id)

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT p_known
            FROM mastery_state
            WHERE user_id = %s AND concept_id = %s
            """,
            (user_id, concept_id),
        )
        state_row = cur.fetchone()

    if state_row is not None:
        return float(state_row[0])

    # Compatibility path for learners whose state predates mastery_state.
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT mastery_after
            FROM interactions
            WHERE user_id = %s
              AND concept_id = %s
              AND mastery_after IS NOT NULL
            ORDER BY answered_at DESC, id DESC
            LIMIT 1
            """,
            (user_id, concept_id),
        )

        row = cur.fetchone()

    if row is None:
        return float(initial_mastery)

    return float(row[0])


def upsert_mastery_state_in_transaction(
    conn: Connection,
    user_id: int | str,
    concept_id: str,
    mastery: float,
) -> None:
    """Persist the canonical learner-KC mastery inside the answer transaction."""
    user_id = _normalise_user_id(user_id)
    if isinstance(mastery, bool):
        raise ValueError("mastery must be numeric")
    try:
        mastery = float(mastery)
    except (TypeError, ValueError) as exc:
        raise ValueError("mastery must be numeric") from exc
    if not math.isfinite(mastery) or not 0 <= mastery <= 1:
        raise ValueError("mastery must be finite and between 0 and 1")
    if not isinstance(concept_id, str) or not concept_id.strip():
        raise ValueError("concept_id is required")

    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO mastery_state (user_id, concept_id, p_known, initialized_from)
            VALUES (%s, %s, %s, 'bkt_prior')
            ON CONFLICT (user_id, concept_id)
            DO UPDATE SET p_known = EXCLUDED.p_known, updated_at = CURRENT_TIMESTAMP
            """,
            (user_id, concept_id, mastery),
        )


# ---------------------------------------------------------
# RECENT STUDENT RESPONSES
# ---------------------------------------------------------

def get_recent_responses_in_transaction(
    conn: Connection,
    user_id: int | str,
    concept_id: str,
    limit: int = 5,
) -> list[int]:
    """
    Return recent responses in chronological order.

    Database retrieves newest first; Python reverses the result.
    """

    user_id = _normalise_user_id(user_id)

    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise ValueError("limit must be a positive integer")

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT response
            FROM interactions
            WHERE user_id = %s
              AND concept_id = %s
            ORDER BY answered_at DESC, id DESC
            LIMIT %s
            """,
            (user_id, concept_id, limit),
        )

        rows = cur.fetchall()

    return [int(row[0]) for row in reversed(rows)]


# ---------------------------------------------------------
# INTERACTION INSERTION
# ---------------------------------------------------------


def insert_interaction_in_transaction(
    conn: Connection,
    *,
    user_id: int | str,
    concept_id: str,
    question_id: str,
    question_external_id: str,
    assignment_id: str,
    question_text: str,
    student_answer: str,
    response: int,
    correct: bool,
    difficulty: int,
    predicted_p_correct: float,
    mastery_before: float,
    mastery_after: float,
    action: str,
    response_time_ms: int | None = None,
    hints_used: int = 0,
) -> int:
    """
    Persist one graded interaction.

    The correct column is generated by PostgreSQL from response.
    Does not store the correct answer or private check payload.
    """

    user_id = _normalise_user_id(user_id)

    if isinstance(response, bool) or response not in (0, 1):
        raise ValueError("response must be integer 0 or 1")

    if not isinstance(correct, bool) or correct != (response == 1):
        raise ValueError("correct and response must agree")

    if isinstance(difficulty, bool) or not isinstance(difficulty, int):
        raise ValueError("difficulty must be an integer")

    if not 0 <= difficulty <= 100:
        raise ValueError("difficulty must be between 0 and 100")

    if (
        isinstance(hints_used, bool)
        or not isinstance(hints_used, int)
        or hints_used < 0
    ):
        raise ValueError("hints_used must be a non-negative integer")

    if response_time_ms is not None:
        if (
            isinstance(response_time_ms, bool)
            or not isinstance(response_time_ms, int)
            or response_time_ms < 0
        ):
            raise ValueError(
                "response_time_ms must be a non-negative integer"
            )

    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO interactions (
                user_id,
                concept_id,
                question_id,
                question_external_id,
                question_text,
                student_answer,
                response,
                difficulty,
                predicted_p_correct,
                mastery_before,
                mastery_after,
                action,
                response_time_ms,
                hints_used,
                assignment_id
            )
            VALUES (
                %s,
                %s,
                %s::uuid,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s::uuid
            )
            RETURNING id
            """,
            (
                user_id,
                concept_id,
                question_id,
                question_external_id,
                question_text,
                student_answer,
                response,
                difficulty,
                predicted_p_correct,
                mastery_before,
                mastery_after,
                action,
                response_time_ms,
                hints_used,
                assignment_id,
            ),
        )

        row = cur.fetchone()

    return row[0]

# ---------------------------------------------------------
# MARK ASSIGNMENT AS ANSWERED
# ---------------------------------------------------------

def mark_assignment_answered_in_transaction(
    conn: Connection,
    user_id: int | str,
    assignment_id: str,
) -> None:
    """
    Mark an active assignment as answered.

    Raises LookupError if the assignment is missing,
    belongs to another student, or is no longer active.
    """

    user_id = _normalise_user_id(user_id)
    assignment_id = _normalise_uuid(assignment_id)

    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE question_assignments
            SET
                status = 'answered',
                answered_at = CURRENT_TIMESTAMP
            WHERE id = %s::uuid
              AND user_id = %s
              AND status = 'active'
            RETURNING id
            """,
            (assignment_id, user_id),
        )

        row = cur.fetchone()

    if row is None:
        raise LookupError(
            "Assignment not found, not owned by student, "
            "or already answered."
        )
