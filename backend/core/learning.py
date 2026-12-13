from __future__ import annotations

from datetime import datetime

from config import TUTOR_CONFIG
from core.adaptive import Decision, decide_next
from core.db import connection
from core.bkt_parameters import BKT_MODEL
from core.misconceptions import fix_for_tag
from core.policy import choose_action, is_mastered
from core.repository import (
    get_active_assignment_in_transaction,
    get_learning_records_in_transaction,
    get_or_create_active_assignment_in_transaction,
    get_recent_activity,
    get_adaptive_histories_in_transaction,
    get_easy_question_counts_in_transaction,
    get_latest_decision_log_in_transaction,
    get_step_back_questions_since_by_concept_in_transaction,
    insert_decision_log_in_transaction,
    lock_student,
    get_questions_since_review_in_transaction,
    get_or_open_session_in_transaction,
    get_session_metrics_in_transaction,
    end_session_in_transaction,
    get_active_session_in_transaction,
    get_session_summary,
    get_student_profile_in_transaction,
)

DIFFICULTY_VALUE = {"easy": 30, "medium": 60, "hard": 85}


def end_current_session(user_id: int | str) -> dict:
    with connection() as conn:
        user_id = lock_student(conn, user_id)
        session = get_active_session_in_transaction(conn, user_id)
        if not session:
            raise LookupError("No active practice session")
        end_session_in_transaction(conn, user_id, str(session["id"]), "student_ended")
        session_id = str(session["id"])
    return get_session_summary(user_id, session_id)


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
        effective_value = row.get("effective_mastery", mastery)
        effective = float(effective_value) if effective_value is not None else None
        policy_mastery = effective if effective is not None else row["prior_mastery"]
        policy_mastery = float(policy_mastery) if policy_mastery is not None else 0.0
        recent = [int(value) for value in (row["recent_responses"] or [])]

        if count == 0:
            status = "available" if unlocked else "not_explored"
        elif effective is not None and is_mastered(effective, recent):
            status = "estimated_strong"
            mastered.add(concept_id)
        else:
            action, _ = choose_action(policy_mastery, recent)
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
            "estimated_understanding_now": effective,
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


def get_or_create_suggested_assignment(user_id: int | str, preferred_concept_id: str | None = None) -> dict:
    return _get_or_create_suggested_assignment(user_id, preferred_concept_id, False)


def continue_practice_session(user_id: int | str, preferred_concept_id: str | None = None) -> dict:
    return _get_or_create_suggested_assignment(user_id, preferred_concept_id, True)


def _get_or_create_suggested_assignment(
    user_id: int | str, preferred_concept_id: str | None, continue_session: bool,
    clock=None, rng=None,
) -> dict:
    """Continue the earliest active learning focus or unlock the next concept."""
    with connection() as conn:
        user_id = lock_student(conn, user_id)
        session = get_or_open_session_in_transaction(
            conn, user_id, continue_session=continue_session,
            idle_minutes=TUTOR_CONFIG.session_idle_minutes,
        )
        if session.get("ended_at") is not None:
            return {"assignment": None, "session": {"ended": True, "end_reason": session.get("end_reason"), "id": str(session["id"]), "summary": None}}
        session_metrics = get_session_metrics_in_transaction(
            conn, user_id, str(session["id"]), TUTOR_CONFIG.session_recent_answers,
        )
        active = get_active_assignment_in_transaction(conn, user_id, str(session["id"]))
        if active:
            return active

        concepts = _status_records(get_learning_records_in_transaction(conn, user_id))
        eligible = [concept for concept in concepts if concept["available"]]
        if preferred_concept_id:
            preferred = [item for item in eligible if item["concept_id"] == preferred_concept_id]
            if not preferred:
                raise LookupError("The selected concept is not currently available.")
            eligible = preferred
        # Preserve existing normal topic/difficulty selection. Adaptive rules
        # override it only when their context says they should fire.
        status_order = ["needs_reinforcement", "learning", "available"]
        if preferred_concept_id and decision.action in {"STEP_BACK", "REVIEW", "NORMAL"}:
            status_order.append("estimated_strong")
        baseline = None
        for status in status_order:
            candidates = [item for item in eligible if item["status"] == status]
            if candidates:
                baseline = min(candidates, key=lambda item: item["_sort_order"])
                break

        histories = get_adaptive_histories_in_transaction(
            conn, user_id, TUTOR_CONFIG.adaptive_history_limit
        )
        question_counts = get_easy_question_counts_in_transaction(
            conn, user_id, DIFFICULTY_VALUE["easy"]
        )
        latest_decision = get_latest_decision_log_in_transaction(conn, user_id)
        learner_speed = get_student_profile_in_transaction(conn, user_id)
        baseline_concept = baseline["concept_id"] if baseline else None
        baseline_mastery = baseline["_policy_mastery"] if baseline else 0.0
        baseline_difficulty = choose_action(
            baseline_mastery, baseline["_recent"] if baseline else []
        )[1]
        difficulty_by_concept = {
            item["concept_id"]: choose_action(item["_policy_mastery"], item["_recent"])[1]
            for item in concepts
        }
        context = {
            "history_by_concept": histories,
            "prerequisites": {item["concept_id"]: item["prerequisites"] for item in concepts},
            "effective_mastery": {item["concept_id"]: item["_policy_mastery"] for item in concepts},
            "easy_question_counts": {key: value["easy_count"] for key, value in question_counts.items()},
            "unseen_easy_question_counts": {key: value["unseen_easy_count"] for key, value in question_counts.items()},
            "baseline_concept_id": baseline_concept,
            "baseline_difficulty": baseline_difficulty,
            "normal_difficulty_by_concept": difficulty_by_concept,
            "latest_decision": latest_decision,
            "latest_action": latest_decision.get("action") if latest_decision else None,
            "step_back_questions_since": get_step_back_questions_since_by_concept_in_transaction(conn, user_id),
        }
        if not eligible and sum(item.get("total_count", 0) for item in question_counts.values()) > 0:
            context["stop_reason"] = "no_assignable_questions"
            context["stop_reason_text"] = "There are no more questions ready for this session. Let’s review what you learned."
        context["review_candidates"] = [
            {"concept_id": item["concept_id"], "effective_mastery": item["_policy_mastery"],
             "expected_gain": max(0.0, 1 - item["_policy_mastery"]) * BKT_MODEL.global_parameters.t * float(learner_speed["learn_mult"])}
            for item in concepts
            if item.get("peak_p", 0) >= TUTOR_CONFIG.review_peak_threshold
            and item.get("_policy_mastery", 1) < TUTOR_CONFIG.review_effective_threshold
            and question_counts.get(item["concept_id"], {}).get("easy_count", 0) > 0
        ]
        context["learn_mult"] = float(learner_speed["learn_mult"])
        context["questions_since_review"] = get_questions_since_review_in_transaction(conn, user_id)
        context["misconception_fix_by_concept"] = {
            concept_id: fix_for_tag(next(
                (attempt.get("misconception") for attempt in reversed(concept_history) if attempt.get("misconception")),
                "",
            ))
            for concept_id, concept_history in histories.items()
        }

        active_step_back = None
        if latest_decision and latest_decision["action"] == "STEP_BACK":
            reason = latest_decision["reason"] or {}
            if isinstance(reason, dict) and reason.get("origin_concept_id"):
                started_at_text = reason.get("step_back_started_at")
                started_at = (
                    datetime.fromisoformat(started_at_text)
                    if started_at_text else latest_decision["created_at"]
                )
                target_concept_id = latest_decision["concept_id"]
                target_history = [
                    attempt for attempt in histories.get(target_concept_id, [])
                    if attempt["answered_at"] > started_at
                ]
                active_step_back = {
                    "origin_concept_id": reason["origin_concept_id"],
                    "target_concept_id": target_concept_id,
                    "step_back_started_at": started_at.isoformat(),
                    "target_history": target_history,
                    "fix_text": reason.get("misconception_fix_text"),
                }
                context["misconception_fix_by_concept"][reason["origin_concept_id"]] = reason.get("misconception_fix_text")
        context["active_step_back"] = active_step_back

        reachable = [item for item in concepts if all(
            context["effective_mastery"].get(prerequisite, 0.0) >= TUTOR_CONFIG.session_reachable_mastery_threshold
            for prerequisite in item["prerequisites"]
        )]
        if sum(item.get("total_count", 0) for item in question_counts.values()) == 0:
            raise LookupError("No eligible questions are currently available.")
        if session_metrics["assigned"] >= TUTOR_CONFIG.max_questions_per_session:
            context["stop_reason"] = "question_limit"
            context["stop_reason_text"] = "You’ve reached this session’s practice limit. Let’s pause and review your progress."
        elif (reachable and all((item.get("_policy_mastery") or 0) >= TUTOR_CONFIG.session_stop_mastery_threshold for item in reachable)
              and len(session_metrics["recent_answers"]) >= TUTOR_CONFIG.session_recent_answers
              and session_metrics["recent_correct"] >= TUTOR_CONFIG.session_min_correct):
            context["stop_reason"] = "mastery"
            context["stop_reason_text"] = "You’ve shown strong understanding across these ideas. Let’s pause and celebrate your progress."

        decision = decide_next(context, TUTOR_CONFIG, clock=clock, rng=rng)
        if decision.action == "STOP":
            stop_concept = baseline_concept or (concepts[0]["concept_id"] if concepts else None)
            if stop_concept:
                insert_decision_log_in_transaction(
                    conn, user_id=user_id, concept_id=stop_concept,
                    mastery=context["effective_mastery"].get(stop_concept, 0.0),
                    action="STOP", target_difficulty=None,
                    reason={"reason_code": decision.reason_code,
                            "reason_text": decision.reason_text,
                            "end_reason": context["stop_reason"],
                            "inputs": {"session_questions": session_metrics["assigned"]}},
                )
            end_session_in_transaction(conn, user_id, str(session["id"]), context["stop_reason"])
            return {"assignment": None, "session": {"ended": True, "end_reason": context["stop_reason"], "id": str(session["id"]), "summary": None}}
        if preferred_concept_id:
            preferred = next(item for item in eligible if item["concept_id"] == preferred_concept_id)
            preferred_difficulty = choose_action(preferred["_policy_mastery"], preferred["_recent"])[1]
            decision = Decision(
                "NORMAL", preferred_concept_id, preferred_difficulty,
                "STUDENT_SELECTED_TOPIC", "You chose this topic, so let’s practise it now."
                + (" " + context["misconception_fix_by_concept"].get(preferred_concept_id, "")
                   if context["misconception_fix_by_concept"].get(preferred_concept_id) else ""),
            )

        if decision.concept_id is None:
            raise LookupError("No eligible questions are currently available.")
        assignment = get_or_create_active_assignment_in_transaction(
            conn,
            user_id,
            decision.concept_id,
            DIFFICULTY_VALUE[decision.difficulty_label],
            exact_difficulty=decision.action in {"REMEDIATE_MISCONCEPTION", "STEP_BACK"},
            require_unseen=decision.action == "REMEDIATE_MISCONCEPTION",
            session_id=str(session["id"]),
            exclude_recent_repeats=decision.action == "REVIEW",
            recent_limit=TUTOR_CONFIG.review_assignment_history,
        )

        origin_concept_id = (
            active_step_back["origin_concept_id"] if active_step_back else baseline_concept
        )
        step_back_started_at = decision.step_back_started_at
        if decision.action == "STEP_BACK" and active_step_back:
            step_back_started_at = active_step_back["step_back_started_at"]
        reason_payload = {
            "reason_code": decision.reason_code,
            "reason_text": decision.reason_text,
            "assignment_id": assignment["assignment_id"],
            "inputs": {
                "source_mastery": context["effective_mastery"].get(origin_concept_id, 0.0),
                "tagged_recent_answers": sum(
                    1 for attempt in histories.get(origin_concept_id, [])[-TUTOR_CONFIG.misconception_window:]
                    if attempt.get("misconception")
                ),
                "recent_responses": [
                    int(item["response"])
                    for item in histories.get(origin_concept_id, [])[-TUTOR_CONFIG.adaptive_history_limit:]
                ],
            },
        }
        if decision.action == "STEP_BACK":
            reason_payload["origin_concept_id"] = origin_concept_id or decision.concept_id
            reason_payload["step_back_started_at"] = step_back_started_at
            fix_text = context["misconception_fix_by_concept"].get(origin_concept_id or "")
            if fix_text:
                reason_payload["misconception_fix_text"] = fix_text
        insert_decision_log_in_transaction(
            conn,
            user_id=user_id,
            concept_id=decision.concept_id,
            mastery=context["effective_mastery"].get(decision.concept_id, 0.0),
            action=decision.action,
            target_difficulty=int(assignment["difficulty"]),
            reason=reason_payload,
        )
        assignment["reason"] = decision.reason_text
        return assignment

    raise LookupError("No eligible questions are currently available.")
