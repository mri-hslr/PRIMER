
from __future__ import annotations

import json
import math
import random
from typing import Optional
from uuid import UUID

from psycopg import Connection
from psycopg.rows import dict_row

from core.db import connection
from core.bkt_parameters import BKT_MODEL


class HintLimitError(Exception):
    """Raised when an active assignment has no unrevealed hints left."""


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
    """Return safe assignment data without hints or grading material."""
    hints_total = row.get("hints_total")
    if hints_total is None:
        hints_total = len(row.get("hints") or [])
    safe = {
        "assignment_id": str(row["assignment_id"]),
        "question_id": str(row["question_id"]),
        "external_id": row["external_id"],
        "concept_id": row["concept_id"],
        "difficulty": row["difficulty"],
        "question_text": row["question_text"],
        "hints_total": int(hints_total),
        "hints_revealed": int(row.get("hints_revealed") or 0),
    }
    answer = row.get("answer")
    wrong_options = row.get("wrong_options") or []
    if isinstance(answer, str) and answer and isinstance(wrong_options, list):
        choices = [answer]
        choices.extend(
            option["text"] for option in wrong_options
            if isinstance(option, dict) and isinstance(option.get("text"), str)
        )
        if len(choices) > 1:
            random.SystemRandom().shuffle(choices)
            safe["choices"] = choices
    if row.get("reason"):
        safe["reason"] = row["reason"]
    return safe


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
                INSERT INTO mastery_state (user_id, concept_id, p_known, peak_p, initialized_from)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (user_id, concept_id) DO NOTHING
                """,
                [
                    (
                        user_id,
                        row[0],
                        row[1] if row[1] is not None else BKT_MODEL.parameters_for(row[0]).l0,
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
                ms.peak_p,
                ms.updated_at AS mastery_updated_at,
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
                stats.last_activity_at, ms.p_known, ms.peak_p, ms.updated_at
            ORDER BY s.sort_order
            """,
            (user_id, user_id, user_id),
        )
        records = cur.fetchall()
    from datetime import datetime, timezone
    from config import TUTOR_CONFIG
    from core.adaptive_signals import effective_mastery
    now = datetime.now(timezone.utc)
    for row in records:
        stored = row.get("mastery_after")
        updated = row.get("mastery_updated_at")
        row["effective_mastery"] = effective_mastery(stored, updated, now, TUTOR_CONFIG.decay_per_day)
        row["peak_p"] = float(row.get("peak_p") if row.get("peak_p") is not None else (stored or 0.0))
    return records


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


def get_active_assignment_in_transaction(conn: Connection, user_id: int | str, session_id: str | None = None) -> Optional[dict]:
    user_id = _normalise_user_id(user_id)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            WITH served AS (
                UPDATE question_assignments
                SET first_served_at = COALESCE(first_served_at, CURRENT_TIMESTAMP),
                    session_id = COALESCE(%s, session_id)
                WHERE user_id = %s AND status = 'active'
                RETURNING id, user_id, question_id, concept_id, difficulty,
                          hints_revealed, session_id
            )
            SELECT a.id AS assignment_id, q.id AS question_id, q.external_id,
                   a.concept_id, a.difficulty, q.question_text, q.answer,
                   q.wrong_options,
                   jsonb_array_length(COALESCE(q.hints, '[]'::jsonb)) AS hints_total,
                   a.hints_revealed,
                   (SELECT d.reason->>'reason_text'
                    FROM decision_logs d
                    WHERE d.user_id = a.user_id
                      AND d.reason->>'assignment_id' = a.id::text
                    ORDER BY d.created_at DESC, d.id DESC
                    LIMIT 1) AS reason
            FROM served a
            JOIN polynomial_questions q ON q.id = a.question_id
            LIMIT 1
            """,
            (session_id, user_id),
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
    *,
    exact_difficulty: bool = False,
    require_unseen: bool = False,
    session_id: str | None = None,
    exclude_recent_repeats: bool = False,
    recent_limit: int = 10,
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
            WITH served AS (
                UPDATE question_assignments
                SET first_served_at = COALESCE(first_served_at, CURRENT_TIMESTAMP),
                    session_id = COALESCE(%s, session_id)
                WHERE user_id = %s AND status = 'active'
                RETURNING id, user_id, question_id, concept_id, difficulty,
                          hints_revealed, session_id
            )
            SELECT
                a.id AS assignment_id,
                q.id AS question_id,
                q.external_id,
                a.concept_id,
                a.difficulty,
                q.question_text,
                q.answer,
                q.wrong_options,
                jsonb_array_length(COALESCE(q.hints, '[]'::jsonb)) AS hints_total,
                a.hints_revealed,
                (SELECT d.reason->>'reason_text'
                 FROM decision_logs d
                 WHERE d.user_id = a.user_id
                   AND d.reason->>'assignment_id' = a.id::text
                 ORDER BY d.created_at DESC, d.id DESC
                 LIMIT 1) AS reason
            FROM served a
            JOIN polynomial_questions q
                ON q.id = a.question_id
            LIMIT 1
            """,
            (session_id, user_id),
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
                q.answer,
                q.wrong_options,
                jsonb_array_length(COALESCE(q.hints, '[]'::jsonb)) AS hints_total
            FROM polynomial_questions q
            JOIN skills s
                ON s.concept_id = q.concept_id
            WHERE q.concept_id = %s
              AND q.is_active = TRUE
              AND q.is_probe = FALSE
              AND s.is_active = TRUE
              AND (%s = FALSE OR q.difficulty = %s)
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
            (concept_id, exact_difficulty, target_difficulty, user_id, target_difficulty),
        )

        question = cur.fetchone()

        # If all eligible questions were previously assigned,
        # allow a repeat.
        if question is None and not require_unseen:
            cur.execute(
                """
                SELECT
                    q.id,
                    q.external_id,
                    q.concept_id,
                    q.difficulty,
                    q.question_text,
                    q.answer,
                    q.wrong_options,
                    jsonb_array_length(COALESCE(q.hints, '[]'::jsonb)) AS hints_total
                FROM polynomial_questions q
                JOIN skills s
                    ON s.concept_id = q.concept_id
                WHERE q.concept_id = %s
                  AND q.is_active = TRUE
                  AND q.is_probe = FALSE
                  AND s.is_active = TRUE
                  AND (%s = FALSE OR q.difficulty = %s)
                  AND (%s = FALSE OR NOT EXISTS (
                      SELECT 1 FROM (
                          SELECT question_id FROM question_assignments
                          WHERE user_id = %s ORDER BY assigned_at DESC LIMIT %s
                      ) recent WHERE recent.question_id = q.id
                  ))
                ORDER BY
                    ABS(q.difficulty - %s),
                    random()
                LIMIT 1
                """,
                (concept_id, exact_difficulty, target_difficulty, exclude_recent_repeats,
                 user_id, recent_limit, target_difficulty),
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
                difficulty,
                first_served_at,
                session_id
            )
            VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP, %s)
            RETURNING id::text AS assignment_id
            """,
            (
                user_id,
                question["id"],
                question["concept_id"],
                question["difficulty"],
                session_id,
            ),
        )

        assignment = cur.fetchone()

        return _safe_assignment({
            "assignment_id": assignment["assignment_id"],
            "question_id": str(question["id"]),
            "external_id": question["external_id"],
            "concept_id": question["concept_id"],
            "difficulty": question["difficulty"],
            "question_text": question["question_text"],
            "hints_total": int(question.get("hints_total", len(question.get("hints") or []))),
            "hints_revealed": 0,
            "answer": question.get("answer"),
            "wrong_options": question.get("wrong_options"),
        })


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
                a.hints_revealed,
                a.first_served_at,
                a.session_id,
                q.external_id,
                q.question_text,
                q.answer,
                q.solution,
                q.check_payload,
                q.wrong_options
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


def get_next_hint_in_transaction(
    conn: Connection,
    user_id: int | str,
    assignment_id: str,
) -> dict:
    """Reveal and count one hint for an owned active assignment."""
    user_id = _normalise_user_id(user_id)
    assignment_id = _normalise_uuid(assignment_id)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT a.hints_revealed,
                   jsonb_array_length(COALESCE(q.hints, '[]'::jsonb)) AS hints_total,
                   q.hints ->> a.hints_revealed AS hint
            FROM question_assignments a
            JOIN polynomial_questions q ON q.id = a.question_id
            WHERE a.id = %s AND a.user_id = %s AND a.status = 'active'
            FOR UPDATE OF a
            """,
            (assignment_id, user_id),
        )
        row = cur.fetchone()
        if row is None:
            raise LookupError("Active assignment not found.")
        if int(row["hints_revealed"]) >= int(row["hints_total"]) or not row["hint"]:
            raise HintLimitError("No unrevealed hints remain.")
        cur.execute(
            """
            UPDATE question_assignments
            SET hints_revealed = hints_revealed + 1
            WHERE id = %s AND user_id = %s AND status = 'active'
            RETURNING hints_revealed
            """,
            (assignment_id, user_id),
        )
        updated = cur.fetchone()
        return {
            "hint": row["hint"],
            "hints_revealed": int(updated["hints_revealed"]),
            "hints_total": int(row["hints_total"]),
        }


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
    now=None,
) -> float:
    """
    Return the latest persisted mastery for a student and concept.

    If the student has no previous interaction, use P(L0).
    """

    user_id = _normalise_user_id(user_id)

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT p_known, updated_at
            FROM mastery_state
            WHERE user_id = %s AND concept_id = %s
            """,
            (user_id, concept_id),
        )
        state_row = cur.fetchone()

    if state_row is not None:
        from datetime import datetime, timezone
        from config import TUTOR_CONFIG
        from core.adaptive_signals import effective_mastery
        return float(effective_mastery(
            float(state_row[0]), state_row[1] if len(state_row) > 1 else None,
            now or datetime.now(timezone.utc),
            TUTOR_CONFIG.decay_per_day,
        ))

    # Compatibility path for learners whose state predates mastery_state.
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT mastery_after, answered_at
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

    from datetime import datetime, timezone
    from config import TUTOR_CONFIG
    from core.adaptive_signals import effective_mastery
    return float(effective_mastery(
        float(row[0]), row[1] if len(row) > 1 else None,
        now or datetime.now(timezone.utc), TUTOR_CONFIG.decay_per_day,
    ))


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
            INSERT INTO mastery_state (user_id, concept_id, p_known, peak_p, initialized_from)
            VALUES (%s, %s, %s, %s, 'bkt_prior')
            ON CONFLICT (user_id, concept_id)
            DO UPDATE SET p_known = EXCLUDED.p_known,
                          peak_p = GREATEST(mastery_state.peak_p, EXCLUDED.p_known),
                          updated_at = CURRENT_TIMESTAMP
            """,
            (user_id, concept_id, mastery, mastery),
        )


def get_student_profile_in_transaction(conn: Connection, user_id: int | str) -> dict:
    user_id = _normalise_user_id(user_id)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT learn_mult, n_obs FROM student_profile WHERE user_id = %s", (user_id,))
        row = cur.fetchone()
    return row or {"learn_mult": 1.0, "n_obs": 0}


def get_prerequisite_mastery_in_transaction(conn: Connection, user_id: int | str, concept_id: str, *, now=None) -> dict[str, float]:
    user_id = _normalise_user_id(user_id)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("""
            SELECT sp.prerequisite_concept_id, ms.p_known, ms.updated_at, bp.p_l0
            FROM skill_prerequisites sp
            LEFT JOIN mastery_state ms ON ms.user_id=%s AND ms.concept_id=sp.prerequisite_concept_id
            LEFT JOIN LATERAL (SELECT p_l0 FROM bkt_parameters WHERE concept_id=sp.prerequisite_concept_id AND is_active=TRUE ORDER BY created_at DESC LIMIT 1) bp ON TRUE
            WHERE sp.concept_id=%s
        """, (user_id, concept_id))
        rows = cur.fetchall()
    from datetime import datetime, timezone
    from config import TUTOR_CONFIG
    from core.adaptive_signals import effective_mastery
    now = now or datetime.now(timezone.utc)
    return {row["prerequisite_concept_id"]: effective_mastery(
        row["p_known"] if row["p_known"] is not None else row["p_l0"],
        row["updated_at"], now, TUTOR_CONFIG.decay_per_day,
    ) for row in rows}


def get_learning_speed_history_in_transaction(conn: Connection, user_id: int | str, limit: int) -> list[dict]:
    user_id = _normalise_user_id(user_id)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("""
            SELECT response, update_weight
            FROM interactions WHERE user_id = %s
            ORDER BY answered_at DESC, id DESC LIMIT %s
        """, (user_id, limit))
        return list(reversed(cur.fetchall()))


def upsert_student_profile_in_transaction(conn: Connection, user_id: int | str, learn_mult: float, n_obs: int) -> None:
    user_id = _normalise_user_id(user_id)
    with conn.cursor() as cur:
        cur.execute("""
            INSERT INTO student_profile (user_id, learn_mult, n_obs)
            VALUES (%s, %s, %s)
            ON CONFLICT (user_id) DO UPDATE SET
                learn_mult = EXCLUDED.learn_mult, n_obs = EXCLUDED.n_obs,
                updated_at = CURRENT_TIMESTAMP
        """, (user_id, learn_mult, n_obs))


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


def get_recent_misconception_history_in_transaction(
    conn: Connection, user_id: int | str, concept_id: str, limit: int,
) -> list[dict]:
    """Fetch the latest interactions, including untagged answers, chronologically."""
    user_id = _normalise_user_id(user_id)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT response, misconception, answered_at
            FROM interactions
            WHERE user_id = %s AND concept_id = %s
            ORDER BY answered_at DESC, id DESC
            LIMIT %s
            """,
            (user_id, concept_id, limit),
        )
        return list(reversed(cur.fetchall()))


def get_adaptive_histories_in_transaction(
    conn: Connection, user_id: int | str, limit: int,
) -> dict[str, list[dict]]:
    """Fetch the latest interactions per concept for the pure policy context."""
    user_id = _normalise_user_id(user_id)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT concept_id, response, misconception, hints_used,
                   response_time_ms, answered_at
            FROM (
                SELECT concept_id, response, misconception, hints_used,
                       response_time_ms, answered_at, id,
                       ROW_NUMBER() OVER (
                           PARTITION BY concept_id
                           ORDER BY answered_at DESC, id DESC
                       ) AS position
                FROM interactions
                WHERE user_id = %s
            ) recent
            WHERE position <= %s
            ORDER BY concept_id, answered_at, id
            """,
            (user_id, limit),
        )
        rows = cur.fetchall()
    histories: dict[str, list[dict]] = {}
    for row in rows:
        histories.setdefault(row["concept_id"], []).append(row)
    return histories


def get_easy_question_counts_in_transaction(
    conn: Connection, user_id: int | str, easy_difficulty: int,
) -> dict[str, dict[str, int]]:
    user_id = _normalise_user_id(user_id)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT s.concept_id,
                   COUNT(q.id) FILTER (WHERE q.difficulty = %s)::integer AS easy_count,
                   COUNT(q.id)::integer AS total_count,
                   COUNT(q.id) FILTER (
                       WHERE q.difficulty = %s AND NOT EXISTS (
                           SELECT 1 FROM question_assignments a
                           WHERE a.user_id = %s AND a.question_id = q.id
                       )
                   )::integer AS unseen_easy_count
            FROM skills s
            LEFT JOIN polynomial_questions q
                ON q.concept_id = s.concept_id
               AND q.is_active = TRUE
               AND q.is_probe = FALSE
            WHERE s.is_active = TRUE
            GROUP BY s.concept_id
            """,
            (easy_difficulty, easy_difficulty, user_id),
        )
        return {
            row["concept_id"]: {
                "easy_count": int(row["easy_count"] or 0),
                "total_count": int(row["total_count"] or 0),
                "unseen_easy_count": int(row["unseen_easy_count"] or 0),
            }
            for row in cur.fetchall()
        }


def get_latest_decision_log_in_transaction(conn: Connection, user_id: int | str) -> Optional[dict]:
    user_id = _normalise_user_id(user_id)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT action, concept_id, reason, created_at
            FROM decision_logs
            WHERE user_id = %s
            ORDER BY created_at DESC, id DESC
            LIMIT 1
            """,
            (user_id,),
        )
        return cur.fetchone()


def get_questions_since_review_in_transaction(conn: Connection, user_id: int | str) -> int:
    user_id = _normalise_user_id(user_id)
    with conn.cursor() as cur:
        cur.execute("""
            SELECT COUNT(*) FROM interactions i
            WHERE i.user_id = %s AND i.answered_at > COALESCE(
                (SELECT MAX(d.created_at) FROM decision_logs d
                 WHERE d.user_id = %s AND d.action = 'REVIEW'),
                '-infinity'::timestamptz
            )
        """, (user_id, user_id))
        row = cur.fetchone()
    return int(row[0])


def get_or_open_session_in_transaction(conn: Connection, user_id: int | str, *, continue_session=False, idle_minutes=30) -> dict:
    user_id = _normalise_user_id(user_id)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT * FROM practice_sessions WHERE user_id=%s ORDER BY started_at DESC LIMIT 1 FOR UPDATE", (user_id,))
        row = cur.fetchone()
        if row and row["ended_at"] is None:
            cur.execute("SELECT MAX(answered_at) AS activity FROM interactions WHERE session_id=%s", (row["id"],))
            activity = cur.fetchone()["activity"] or row["started_at"]
            cur.execute("SELECT CURRENT_TIMESTAMP AS now")
            now = cur.fetchone()["now"]
            if (now - activity).total_seconds() > idle_minutes * 60:
                cur.execute("UPDATE practice_sessions SET ended_at=CURRENT_TIMESTAMP, end_reason='idle' WHERE id=%s", (row["id"],))
                row = None
        if row and row["ended_at"] is not None and not continue_session:
            return row
        if row and row["ended_at"] is not None and continue_session:
            row = None
        if row is None:
            cur.execute("INSERT INTO practice_sessions(user_id) VALUES (%s) RETURNING *", (user_id,))
            row = cur.fetchone()
    return row


def get_session_metrics_in_transaction(conn: Connection, user_id: int | str, session_id: str, recent_limit: int) -> dict:
    user_id = _normalise_user_id(user_id)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT response FROM interactions WHERE user_id=%s AND session_id=%s ORDER BY answered_at DESC,id DESC LIMIT %s", (user_id, session_id, recent_limit))
        recent = [r["response"] for r in cur.fetchall()]
        cur.execute("SELECT COUNT(*)::int AS questions, COUNT(*) FILTER (WHERE response=1)::int AS correct FROM interactions WHERE user_id=%s AND session_id=%s", (user_id, session_id))
        row = cur.fetchone()
        row["recent_answers"] = list(reversed(recent))
        row["recent_correct"] = sum(recent)
        cur.execute("""
            SELECT COUNT(*)::int AS assigned FROM question_assignments
            WHERE user_id=%s AND session_id=%s
        """, (user_id, session_id))
        row["assigned"] = cur.fetchone()["assigned"]
    return row


def end_session_in_transaction(conn: Connection, user_id: int | str, session_id: str, reason: str) -> None:
    with conn.cursor() as cur:
        cur.execute("UPDATE practice_sessions SET ended_at=COALESCE(ended_at,CURRENT_TIMESTAMP), end_reason=COALESCE(end_reason,%s) WHERE id=%s AND user_id=%s", (reason, session_id, _normalise_user_id(user_id)))


def get_active_session_in_transaction(conn: Connection, user_id: int | str) -> dict | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT id FROM practice_sessions WHERE user_id=%s AND ended_at IS NULL ORDER BY started_at DESC LIMIT 1 FOR UPDATE", (_normalise_user_id(user_id),))
        return cur.fetchone()


def get_session_summary(user_id: int | str, session_id: str) -> dict | None:
    user_id = _normalise_user_id(user_id)
    session_id = _normalise_uuid(session_id)
    from config import TUTOR_CONFIG
    with connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT id, started_at, ended_at, end_reason FROM practice_sessions WHERE id=%s AND user_id=%s", (session_id, user_id))
        session = cur.fetchone()
        if not session:
            return None
        cur.execute("""
            SELECT i.concept_id, s.name, COUNT(*)::int AS questions,
                   COUNT(*) FILTER (WHERE i.response=1)::int AS correct,
                   COALESCE(SUM(i.hints_used),0)::int AS hints,
                   (ARRAY_AGG(i.mastery_before ORDER BY i.answered_at, i.id))[1] AS start_mastery,
                   (ARRAY_AGG(i.mastery_after ORDER BY i.answered_at DESC, i.id DESC))[1] AS end_mastery
            FROM interactions i JOIN skills s USING(concept_id)
            WHERE i.user_id=%s AND i.session_id=%s GROUP BY i.concept_id,s.name
            ORDER BY questions DESC
        """, (user_id, session_id))
        concepts = cur.fetchall()
        cur.execute("""
            SELECT misconception, COUNT(*) AS hits FROM interactions
            WHERE user_id=%s AND session_id=%s AND misconception IS NOT NULL
            GROUP BY misconception ORDER BY hits DESC LIMIT %s
        """, (user_id, session_id, TUTOR_CONFIG.session_summary_top_misconceptions))
        misconceptions = cur.fetchall()
        cur.execute("""
            SELECT s.concept_id, s.name FROM skills s
            LEFT JOIN mastery_state ms ON ms.user_id=%s AND ms.concept_id=s.concept_id
            WHERE s.is_active=TRUE ORDER BY COALESCE(ms.p_known,0), s.sort_order LIMIT %s
        """, (user_id, TUTOR_CONFIG.session_summary_next_concepts))
        suggested = [r["name"] for r in cur.fetchall()]
    from core.misconceptions import fix_for_tag
    top_misconceptions = [{"tag": row["misconception"], "count": row["hits"], "text": fix_for_tag(row["misconception"])} for row in misconceptions]
    total = sum(row["questions"] for row in concepts)
    return {
        "session": {"id": str(session["id"]), "started_at": session["started_at"].isoformat(),
                    "ended_at": session["ended_at"].isoformat() if session["ended_at"] else None,
                    "end_reason": session["end_reason"]},
        "concepts": [{"concept_id": r["concept_id"], "name": r["name"], "start_mastery": r["start_mastery"],
                      "end_mastery": r["end_mastery"], "questions": r["questions"],
                      "accuracy": r["correct"] / r["questions"] if r["questions"] else 0,
                      "hints_used": r["hints"]} for r in concepts],
        "top_misconceptions": top_misconceptions,
        "practice_next": list(dict.fromkeys(
            [r["name"] for r in sorted(concepts, key=lambda x: (x["end_mastery"] or 0, x["concept_id"]))]
            + suggested
        ))[:TUTOR_CONFIG.session_summary_next_concepts],
        "encouragement": "Every question is a step forward. Keep noticing what you learn.",
        "questions": total,
    }


def consume_chat_rate_limit(user_id: int | str, limit: int, window_seconds: int) -> bool:
    """Atomic fixed-window limiter shared by all backend workers."""
    user_id = _normalise_user_id(user_id)
    with connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(%s::bigint)", (user_id,))
        cur.execute("""
            INSERT INTO chat_rate_limits(user_id, window_started_at, request_count)
            VALUES (%s, to_timestamp(floor(extract(epoch from CURRENT_TIMESTAMP)/%s)*%s), 1)
            ON CONFLICT(user_id, window_started_at) DO UPDATE
              SET request_count=chat_rate_limits.request_count+1
            RETURNING request_count
        """, (user_id, window_seconds, window_seconds))
        count = cur.fetchone()[0]
    return count <= limit


def log_agent_run(user_id: int | str, assignment_id: str | None, tools_called: list[str],
                  fallback_used: bool, guard_triggered: bool, latency_ms: int) -> None:
    user_id = _normalise_user_id(user_id)
    with connection() as conn, conn.cursor() as cur:
        cur.execute("""
            INSERT INTO agent_runs(user_id, assignment_id, tools_called, fallback_used, guard_triggered, latency_ms)
            VALUES (%s, %s::uuid, %s::jsonb, %s, %s, %s)
        """, (user_id, assignment_id, json.dumps(tools_called), fallback_used, guard_triggered, max(0, latency_ms)))


def get_step_back_questions_since_in_transaction(
    conn: Connection, user_id: int | str, origin_concept_id: str,
) -> int | None:
    """Count source-topic answers since its latest step-back decision."""
    user_id = _normalise_user_id(user_id)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT reason, created_at
            FROM decision_logs
            WHERE user_id = %s AND action = 'STEP_BACK'
              AND reason->>'origin_concept_id' = %s
            ORDER BY created_at DESC, id DESC
            LIMIT 1
            """,
            (user_id, origin_concept_id),
        )
        decision = cur.fetchone()
        if decision is None:
            return None
        reason = decision["reason"] or {}
        started_at_value = reason.get("step_back_started_at") if isinstance(reason, dict) else None
        if started_at_value:
            from datetime import datetime
            started_at = datetime.fromisoformat(started_at_value)
        else:
            started_at = decision["created_at"]
        cur.execute(
            """
            SELECT COUNT(*)::integer AS question_count
            FROM interactions
            WHERE user_id = %s AND concept_id = %s AND answered_at > %s
            """,
            (user_id, origin_concept_id, started_at),
        )
        result = cur.fetchone()
        return int(result["question_count"])


def get_step_back_questions_since_by_concept_in_transaction(
    conn: Connection, user_id: int | str,
) -> dict[str, int]:
    """Return source-concept question counts since each latest step-back."""
    user_id = _normalise_user_id(user_id)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            WITH latest AS (
                SELECT DISTINCT ON (reason->>'origin_concept_id')
                       reason->>'origin_concept_id' AS origin_concept_id,
                       reason,
                       created_at
                FROM decision_logs
                WHERE user_id = %s AND action = 'STEP_BACK'
                  AND reason ? 'origin_concept_id'
                ORDER BY reason->>'origin_concept_id', created_at DESC, id DESC
            )
            SELECT latest.origin_concept_id,
                   COUNT(i.id)::integer AS question_count
            FROM latest
            LEFT JOIN interactions i
                ON i.user_id = %s
               AND i.answered_at > COALESCE(
                   (latest.reason->>'step_back_started_at')::timestamptz,
                   latest.created_at
               )
            GROUP BY latest.origin_concept_id
            """,
            (user_id, user_id),
        )
        return {
            row["origin_concept_id"]: int(row["question_count"])
            for row in cur.fetchall()
        }


def insert_decision_log_in_transaction(
    conn: Connection,
    *,
    user_id: int | str,
    concept_id: str,
    mastery: float,
    action: str,
    target_difficulty: int | None,
    reason: dict,
) -> None:
    user_id = _normalise_user_id(user_id)
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO decision_logs
                (user_id, concept_id, mastery_at_decision, action, target_difficulty, reason)
            VALUES (%s, %s, %s, %s, %s, %s::jsonb)
            """,
            (user_id, concept_id, mastery, action, target_difficulty, json.dumps(reason)),
        )


def get_recent_response_times_in_transaction(
    conn: Connection, user_id: int | str, limit: int = 10,
) -> list[int]:
    """Return recent valid server-measured answer times, newest first."""
    user_id = _normalise_user_id(user_id)
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise ValueError("limit must be a positive integer")
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT response_time_ms
            FROM interactions
            WHERE user_id = %s AND server_timing_valid = TRUE
              AND response_time_ms IS NOT NULL
            ORDER BY answered_at DESC, id DESC
            LIMIT %s
            """,
            (user_id, limit),
        )
        rows = cur.fetchall()
    return [int(row[0]) for row in rows]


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
    client_response_time_ms: int | None = None,
    client_hints_used: int | None = None,
    server_timing_valid: bool = False,
    update_weight: float = 1.0,
    low_confidence: bool = False,
    misconception: str | None = None,
    learn_mult: float = 1.0,
    features: dict | None = None,
    session_id: str | None = None,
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
                assignment_id,
                client_response_time_ms,
                client_hints_used,
                server_timing_valid,
                update_weight,
                low_confidence,
                misconception,
                learn_mult,
                features,
                session_id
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
                %s::uuid,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s::jsonb,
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
                client_response_time_ms,
                client_hints_used,
                server_timing_valid,
                update_weight,
                low_confidence,
                misconception,
                learn_mult,
                json.dumps(features or {}),
                session_id,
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
