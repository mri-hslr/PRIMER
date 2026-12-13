"""Misconception matching and teacher-reviewed fix text loading."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from core.grading import normalize_answer, polynomial_answers_equal

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FIXES_PATH = PROJECT_ROOT / "content" / "misconception_fixes.json"
QUESTION_POOLS_PATH = PROJECT_ROOT / "content" / "question_pools"
POLYNOMIAL_KINDS = {"poly_op", "expand_power", "divide"}


def collect_pool_tags(question_pools_path: Path = QUESTION_POOLS_PATH) -> set[str]:
    tags: set[str] = set()
    for path in sorted(question_pools_path.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        questions = payload if isinstance(payload, list) else payload.get("questions", [])
        for question in questions:
            for option in question.get("wrong_options", []) or []:
                tag = option.get("misconception")
                if isinstance(tag, str) and tag.strip():
                    tags.add(tag.strip())
    return tags


@lru_cache(maxsize=4)
def load_misconception_fixes(path: Path = FIXES_PATH) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("needs_teacher_review") is not True:
        raise ValueError("Misconception fixes must be marked needs_teacher_review")
    fixes = data.get("fixes")
    if not isinstance(fixes, dict):
        raise ValueError("Misconception fixes must contain a fixes object")
    missing = collect_pool_tags() - fixes.keys()
    if missing:
        raise ValueError(f"Missing misconception fixes: {', '.join(sorted(missing))}")
    for tag in collect_pool_tags():
        value = fixes[tag]
        if not isinstance(value, dict) or not isinstance(value.get("text"), str) or not value["text"].strip():
            raise ValueError(f"Misconception fix for {tag!r} must have non-empty text")
        if not isinstance(value.get("concept_ids"), list) or not value["concept_ids"]:
            raise ValueError(f"Misconception fix for {tag!r} must list its question concepts")
        if len(re.findall(r"[^.!?]+[.!?](?:\s|$)|[^.!?]+$", value["text"].strip())) > 3:
            raise ValueError(f"Misconception fix for {tag!r} must be at most three sentences")
    return fixes


def match_misconception(
    student_answer: str,
    wrong_options: list[dict] | None,
    check_payload: dict,
) -> str | None:
    """Return a tag only for an exact normalized or polynomial-equal option."""
    normalized = normalize_answer(student_answer)
    for option in wrong_options or []:
        option_text = option.get("text")
        tag = option.get("misconception")
        if not isinstance(option_text, str) or not isinstance(tag, str) or not tag.strip():
            continue
        if normalize_answer(option_text) == normalized:
            return tag.strip()
        if check_payload.get("kind") in POLYNOMIAL_KINDS and polynomial_answers_equal(student_answer, option_text):
            return tag.strip()
    return None


def fix_for_tag(tag: str) -> str | None:
    return load_misconception_fixes().get(tag, {}).get("text")


def remediation_for_tag(tag: str | None, recent_history: list[dict], cfg) -> dict | None:
    if not tag:
        return None
    prior_window = max(0, cfg.misconception_window - 1)
    prior_history = recent_history[-prior_window:] if prior_window else []
    tag_count = sum(
        1 for item in prior_history
        if item.get("misconception") == tag
    ) + 1
    if tag_count < cfg.misconception_remediation_count:
        return None
    text = fix_for_tag(tag)
    return {"tag": tag, "text": text} if text else None
