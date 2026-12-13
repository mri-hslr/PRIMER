"""Pure policy implementing STOP > remediate > step-back > review > normal."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from typing import Callable


@dataclass(frozen=True)
class Decision:
    action: str
    concept_id: str | None
    difficulty_label: str
    reason_code: str
    reason_text: str
    step_back_started_at: str | None = None


def _trailing_correct_count(history: list[dict]) -> int:
    count = 0
    for item in reversed(history):
        if int(item.get("response", 0)) != 1:
            break
        count += 1
    return count


def _most_repeated_tag(history: list[dict], window: int) -> tuple[str | None, int]:
    recent = history[-window:]
    counts = Counter(item.get("misconception") for item in recent if item.get("misconception"))
    if not counts:
        return None, 0
    for item in reversed(recent):
        tag = item.get("misconception")
        if tag and counts[tag] == max(counts.values()):
            return tag, counts[tag]
    return None, 0


def _wrong_streak(history: list[dict]) -> int:
    count = 0
    for item in reversed(history):
        if int(item.get("response", 0)) != 0:
            break
        count += 1
    return count


def decide_next(ctx: dict, cfg, clock: Callable[[], datetime] | None = None, rng=None) -> Decision:
    """Apply first-match policy; normal selection remains supplied by the existing flow."""
    del rng  # reserved for deterministic future policy tie-breaking
    history_by_concept = ctx.get("history_by_concept", {})
    baseline_concept = ctx.get("baseline_concept_id")
    source = baseline_concept
    baseline_difficulty = ctx.get("baseline_difficulty", "medium")

    if ctx.get("stop_reason"):
        return Decision("STOP", None, "easy", "SESSION_STOP", ctx.get("stop_reason_text", "You’ve done a lot of good practice. Let’s pause and look at what you learned."))

    # Continue a recorded step-back until its return condition is satisfied.
    active = ctx.get("active_step_back")
    if active:
        target = active["target_concept_id"]
        target_history = active.get("target_history", [])
        start = active.get("step_back_started_at")
        if (
            len(target_history) >= cfg.step_back_max_questions
            or _trailing_correct_count(target_history) >= cfg.step_back_return_correct_streak
        ):
            origin = active["origin_concept_id"]
            difficulty = ctx.get("normal_difficulty_by_concept", {}).get(origin, "easy")
            return Decision(
                "NORMAL", origin, difficulty, "STEP_BACK_RETURN",
                "You got a couple right on that earlier idea; let’s return to this topic.",
            )
        return Decision(
            "STEP_BACK", target, "easy", "STEP_BACK_CONTINUE",
            "Let’s practise this easier building-block idea a little more."
            + (f" {active.get('fix_text')}" if active.get("fix_text") else ""),
            start,
        )

    # Adaptive rules inspect each concept's recent attempts, not just the
    # concept selected by the unchanged normal chooser.
    triggered = []
    for concept_id, concept_history in history_by_concept.items():
        _, repeat_count = _most_repeated_tag(concept_history, cfg.misconception_window)
        if repeat_count >= cfg.misconception_remediation_count or _wrong_streak(concept_history) >= cfg.wrong_streak_step_back_count:
            last_time = concept_history[-1].get("answered_at") if concept_history else ""
            triggered.append((str(last_time), concept_id))
    if triggered:
        source = max(triggered)[1]

    history = history_by_concept.get(source, []) if source else []
    tag, tag_count = _most_repeated_tag(history, cfg.misconception_window)
    same_tag_stepback = tag is not None and tag_count >= cfg.misconception_step_back_count
    wrong_streak = _wrong_streak(history)
    wrong_streak_stepback = wrong_streak >= cfg.wrong_streak_step_back_count
    # A repeated named misconception is handled first on its second hit;
    # its third hit upgrades to step-back. This keeps the policy precedence
    # while preserving the explicit A1 third-hit rule.
    stuck = same_tag_stepback or (
        wrong_streak_stepback and not (
            tag_count >= cfg.misconception_remediation_count and not same_tag_stepback
        )
    )

    # Step-back outranks remediation after the repeated-mistake threshold.
    if source and stuck:
        questions_since = ctx.get("step_back_questions_since", {}).get(source)
        cooling_down = (
            questions_since is not None
            and questions_since < cfg.step_back_cooldown_questions
        )
        if not cooling_down:
            prerequisites = ctx.get("prerequisites", {}).get(source, [])
            available = [
                concept for concept in prerequisites
                if ctx.get("easy_question_counts", {}).get(concept, 0) > 0
            ]
            if available:
                target = min(
                    available,
                    key=lambda concept: (
                        ctx.get("effective_mastery", {}).get(concept, 0.0), concept
                    ),
                )
                started_at = clock().isoformat() if clock is not None else None
                return Decision(
                    "STEP_BACK", target, "easy", "STEP_BACK_PREREQUISITE",
                    "This idea is tricky right now, so let’s practise an easier building block first.",
                    started_at,
                )
            if not prerequisites:
                started_at = clock().isoformat() if clock is not None else None
                fix_text = ctx.get("misconception_fix_by_concept", {}).get(source)
                return Decision(
                    "STEP_BACK", source, "easy", "STEP_BACK_NO_PREREQUISITE",
                    "This idea is tricky, so let’s try an easier question and review the key idea."
                    + (f" {fix_text}" if fix_text else ""),
                    started_at,
                )
            # If the graph has prerequisites but none currently has an easy
            # question, stay on the source idea and still keep the step easy.
            started_at = clock().isoformat() if clock is not None else None
            fix_text = ctx.get("misconception_fix_by_concept", {}).get(source)
            return Decision(
                "STEP_BACK", source, "easy", "STEP_BACK_NO_ASSIGNABLE_PREREQUISITE",
                "Let’s make this idea easier and review the key point first."
                + (f" {fix_text}" if fix_text else ""), started_at,
            )

    if source and tag is not None and tag_count >= cfg.misconception_remediation_count and not same_tag_stepback:
        if ctx.get("unseen_easy_question_counts", {}).get(source, 0) > 0:
            return Decision(
                "REMEDIATE_MISCONCEPTION", source, "easy", "REPEATED_MISCONCEPTION",
                "You made the same kind of mistake twice, so let’s try an easier question on this idea.",
            )

    review_candidates = ctx.get("review_candidates", [])
    if (review_candidates and ctx.get("latest_action") != "REVIEW"
            and ctx.get("questions_since_review", cfg.review_cooldown_questions) >= cfg.review_cooldown_questions):
        candidate = max(review_candidates, key=lambda item: (item.get("expected_gain", 0), item["concept_id"]))
        return Decision(
            "REVIEW", candidate["concept_id"], candidate.get("difficulty_label", "medium"),
            "SPACED_REVIEW", "You learned this idea before; let’s bring it back for a quick review.",
        )

    reason_code = "STEP_BACK_COOLDOWN" if source and stuck else "NORMAL_CONTINUE"
    reason_text = (
        "Let’s keep practising this idea while we give the earlier step a little space."
        if reason_code == "STEP_BACK_COOLDOWN"
        else "Keep practising this idea to build confidence."
    )
    normal_concept = ctx.get("normal_concept_id", baseline_concept)
    return Decision("NORMAL", normal_concept, baseline_difficulty, reason_code, reason_text)
