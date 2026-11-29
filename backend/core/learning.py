from __future__ import annotations

from core.db import connection
from core.policy import choose_action, is_mastered
from core.repository import (
    get_active_assignment_in_transaction,
    get_learning_records_in_transaction,
    get_or_create_active_assignment_in_transaction,
    get_recent_activity,
    lock_student,
)

DIFFICULTY_VALUE = {"easy": 30, "medium": 60, "hard": 85}


def _iso(value):
    return value.isoformat() if value is not None else None


def _status_records(records: list[dict]) -> list[dict]:
    mastered: set[str] = set()
    result: list[dict] = []
    for row in records:
        concept_id = row["concept_id"]
        prereqs = row["prerequisites"] or []
        count = row["interaction_count"]
        # Preserve access to concepts the learner has already begun, even if
        # estimated prerequisite status later changes.
        unlocked = count > 0 or all(prerequisite in mastered for prerequisite in prereqs)
        mastery = float(row["mastery_after"]) if row["mastery_after"] is not None else None
        policy_mastery = mastery if mastery is not None else row["prior_mastery"]
        policy_mastery = float(policy_mastery) if policy_mastery is not None else 0.0
        recent = [int(value) for value in (row["recent_responses"] or [])]

        if count == 0:
            status = "available" if unlocked else "not_explored"
        elif mastery is not None and is_mastered(mastery, recent):
            status = "estimated_strong"
            mastered.add(concept_id)
        else:
            action, _ = choose_action(mastery or 0.0, recent)
            status = (
                "needs_reinforcement"
                if action in {"TEACH / REMEDIATE", "REVIEW / CHECK UNDERSTANDING"}
                else "learning"
            )

        result.append({
            "concept_id": concept_id,
            "name": row["name"],
            "description": row["description"],
            "prerequisites": list(prereqs),
            "status": status,
            "available": unlocked,
            "estimated_understanding": mastery,
            "interaction_count": int(count),
            "correct_count": int(row["correct_count"]),
            "last_activity_at": _iso(row["last_activity_at"]),
            "_sort_order": row["sort_order"],
            "_recent": recent,
            "_policy_mastery": policy_mastery,
        })
    return result


def get_learning_map(user_id: int | str) -> list[dict]:
    with connection() as conn:
        records = get_learning_records_in_transaction(conn, user_id)
    concepts = _status_records(records)
    for concept in concepts:
        concept.pop("_sort_order", None)
        concept.pop("_recent", None)
        concept.pop("_policy_mastery", None)
    return concepts


def get_progress(user_id: int | str, limit: int = 10) -> dict:
    with connection() as conn:
        records = get_learning_records_in_transaction(conn, user_id)
    concepts = _status_records(records)
    for concept in concepts:
        concept.pop("_sort_order", None)
        concept.pop("_recent", None)
        concept.pop("_policy_mastery", None)
        concept.pop("description", None)
        concept.pop("prerequisites", None)
        concept.pop("available", None)
        concept.pop("status", None)
    activity = get_recent_activity(user_id, limit)
    return {
        "concepts": concepts,
        "recent_activity": [
            {
                "concept_id": row["concept_id"],
                "concept_name": row["concept_name"],
                "correct": bool(row["correct"]),
                "estimated_understanding_after": row["mastery_after"],
                "answered_at": _iso(row["answered_at"]),
            }
            for row in activity
        ],
    }


def get_or_create_suggested_assignment(
    user_id: int | str, preferred_concept_id: str | None = None
) -> dict:
    """Continue the earliest active learning focus or unlock the next concept."""
    with connection() as conn:
        user_id = lock_student(conn, user_id)
        active = get_active_assignment_in_transaction(conn, user_id)
        if active:
            return active

        concepts = _status_records(get_learning_records_in_transaction(conn, user_id))
        eligible = [concept for concept in concepts if concept["available"]]
        if preferred_concept_id:
            preferred = [item for item in eligible if item["concept_id"] == preferred_concept_id]
            if not preferred:
                raise LookupError("The selected concept is not currently available.")
            eligible = preferred
        # Reinforce first; otherwise continue a concept in progress, then follow
        # the seeded skill ordering into the next available concept.
        status_order = ["needs_reinforcement", "learning", "available"]
        if preferred_concept_id:
            status_order.append("estimated_strong")
        for status in status_order:
            candidates = [item for item in eligible if item["status"] == status]
            if candidates:
                chosen = min(candidates, key=lambda item: item["_sort_order"])
                mastery = chosen["_policy_mastery"]
                action, difficulty = choose_action(mastery, chosen["_recent"])
                # The policy currently returns a difficulty label. The action
                # remains authoritative; the bank stores a 0-100 difficulty.
                target = DIFFICULTY_VALUE[difficulty]
                return get_or_create_active_assignment_in_transaction(
                    conn, user_id, chosen["concept_id"], target
                )

    raise LookupError("No eligible questions are currently available.")
