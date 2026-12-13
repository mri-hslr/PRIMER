"""Application service entry points shared by HTTP routes and tutor tools.

The persistence and grading implementations remain in their focused modules;
this module is the stable boundary for callers that need those operations.
"""

from core.answer_service import submit_answer
from core.learning import (
    continue_practice_session,
    get_learning_map,
    get_or_create_suggested_assignment,
    get_progress,
)
from core.db import connection
from core.repository import HintLimitError, get_next_hint_in_transaction, lock_student


def pick_next(user_id: int | str, preferred_concept_id: str | None = None) -> dict:
    """Return or create the authenticated learner's next safe assignment."""
    return get_or_create_suggested_assignment(user_id, preferred_concept_id)


def get_state(user_id: int | str) -> list[dict]:
    """Return the learner's current concept state."""
    return get_learning_map(user_id)


def get_hint(user_id: int | str, assignment_id: str) -> dict:
    """Reveal one hint for the logged-in learner's active assignment."""
    with connection() as conn:
        user_id = lock_student(conn, user_id)
        return get_next_hint_in_transaction(conn, user_id, assignment_id)


__all__ = [
    "get_learning_map", "get_or_create_suggested_assignment", "continue_practice_session", "get_progress",
    "get_hint", "get_state", "pick_next", "submit_answer",
]
