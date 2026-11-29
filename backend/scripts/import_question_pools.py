from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import psycopg
from psycopg.types.json import Jsonb
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
POOL_DIR = ROOT / "content" / "question_pools"
EXPECTED_POOL_COUNT = 19
EXPECTED_QUESTION_COUNT = 190
EXPECTED_PER_POOL = 10
DIFFICULTY_MAP = {"easy": 30, "medium": 60, "hard": 85}

REQUIRED_FIELDS = {
    "id", "concept_id", "question", "answer", "hints", "solution",
    "wrong_options", "check", "difficulty", "is_probe", "verified_by_code",
}


def validate_pools() -> list[dict[str, Any]]:
    files = sorted(POOL_DIR.glob("*.json"))
    if len(files) != EXPECTED_POOL_COUNT:
        raise ValueError(
            f"Expected {EXPECTED_POOL_COUNT} pool files; found {len(files)}"
        )

    questions: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    concept_counts: Counter[str] = Counter()
    difficulty_counts: Counter[str] = Counter()

    for path in files:
        records = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(records, list):
            raise ValueError(f"{path.name}: root must be a JSON array")
        if len(records) != EXPECTED_PER_POOL:
            raise ValueError(
                f"{path.name}: expected {EXPECTED_PER_POOL} questions; "
                f"found {len(records)}"
            )

        pool_concepts: set[str] = set()
        for index, q in enumerate(records, start=1):
            label = f"{path.name}, question #{index}"
            if not isinstance(q, dict):
                raise ValueError(f"{label}: expected a JSON object")

            missing = REQUIRED_FIELDS - q.keys()
            if missing:
                raise ValueError(f"{label}: missing fields {sorted(missing)}")

            for field in ("id", "concept_id", "question", "answer", "solution"):
                if not isinstance(q[field], str) or not q[field].strip():
                    raise ValueError(f"{label}: {field} must be a non-empty string")

            if q["id"] in seen_ids:
                raise ValueError(f"{label}: duplicate question ID {q['id']}")
            seen_ids.add(q["id"])

            pool_concepts.add(q["concept_id"])
            concept_counts[q["concept_id"]] += 1

            if not isinstance(q["hints"], list) or not all(
                isinstance(x, str) for x in q["hints"]
            ):
                raise ValueError(f"{label}: hints must be an array of strings")

            if not isinstance(q["wrong_options"], list):
                raise ValueError(f"{label}: wrong_options must be an array")
            for j, option in enumerate(q["wrong_options"]):
                if (
                    not isinstance(option, dict)
                    or not isinstance(option.get("text"), str)
                    or not isinstance(option.get("misconception"), str)
                ):
                    raise ValueError(
                        f"{label}: wrong_options[{j}] needs text and misconception strings"
                    )

            if not isinstance(q["check"], dict):
                raise ValueError(f"{label}: check must be an object")

            if q["difficulty"] not in DIFFICULTY_MAP:
                raise ValueError(
                    f"{label}: invalid difficulty {q['difficulty']!r}"
                )
            difficulty_counts[q["difficulty"]] += 1

            if not isinstance(q["is_probe"], bool):
                raise ValueError(f"{label}: is_probe must be boolean")
            if not isinstance(q["verified_by_code"], bool):
                raise ValueError(f"{label}: verified_by_code must be boolean")

            q["_common_mistakes"] = sorted({
                option["misconception"] for option in q["wrong_options"]
            })
            questions.append(q)

        if len(pool_concepts) != 1:
            raise ValueError(
                f"{path.name}: expected one concept per pool, got {sorted(pool_concepts)}"
            )

    if len(questions) != EXPECTED_QUESTION_COUNT:
        raise ValueError(
            f"Expected {EXPECTED_QUESTION_COUNT} questions; found {len(questions)}"
        )
    if len(concept_counts) != EXPECTED_POOL_COUNT:
        raise ValueError(
            f"Expected {EXPECTED_POOL_COUNT} concepts; found {len(concept_counts)}"
        )

    wrong_counts = {k: v for k, v in concept_counts.items() if v != EXPECTED_PER_POOL}
    if wrong_counts:
        raise ValueError(f"Incorrect per-concept counts: {wrong_counts}")

    print("LOCAL VALIDATION")
    print(f"Pool files: {len(files)}")
    print(f"Questions: {len(questions)}")
    print(f"Unique IDs: {len(seen_ids)}")
    print(f"Concepts: {len(concept_counts)}")
    print(f"Difficulty distribution: {dict(sorted(difficulty_counts.items()))}")
    print(f"Probe questions: {sum(q['is_probe'] for q in questions)}")
    print(f"Code-verified questions: {sum(q['verified_by_code'] for q in questions)}")
    return questions


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Insert the validated questions. Without this flag, only dry-run.",
    )
    args = parser.parse_args()

    load_dotenv(ROOT / ".env")
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise ValueError("DATABASE_URL is missing")

    questions = validate_pools()
    counts = Counter(q["concept_id"] for q in questions)

    with psycopg.connect(database_url) as conn:
        db_concepts = {
            row[0] for row in conn.execute(
                "SELECT concept_id FROM skills WHERE is_active = TRUE"
            ).fetchall()
        }
        pool_concepts = set(counts)

        if pool_concepts != db_concepts:
            raise ValueError(
                f"Concept mismatch. Missing pools: {sorted(db_concepts - pool_concepts)}; "
                f"unknown pool concepts: {sorted(pool_concepts - db_concepts)}"
            )

        existing = conn.execute(
            "SELECT COUNT(*) FROM polynomial_questions"
        ).fetchone()[0]
        print("\nDATABASE VALIDATION")
        print(f"Active concepts: {len(db_concepts)}")
        print(f"Existing question rows: {existing}")

        if existing != 0:
            raise ValueError(
                "Question table is not empty. Import stopped to avoid overwriting "
                "or duplicating existing question data."
            )

        if not args.apply:
            print("\nDRY RUN COMPLETE — no rows inserted.")
            print("After reviewing this report, run with --apply to import.")
            return 0

        sql = """
            INSERT INTO polynomial_questions (
                external_id, concept_id, difficulty, question_text, answer,
                hints, solution, common_mistakes, wrong_options, check_payload,
                source_type, is_probe, verified_by_code
            )
            VALUES (
                %(external_id)s, %(concept_id)s, %(difficulty)s, %(question_text)s,
                %(answer)s, %(hints)s, %(solution)s, %(common_mistakes)s,
                %(wrong_options)s, %(check_payload)s, 'bank', %(is_probe)s,
                %(verified_by_code)s
            )
        """

        with conn.transaction():
            for q in questions:
                conn.execute(sql, {
                    "external_id": q["id"],
                    "concept_id": q["concept_id"],
                    "difficulty": DIFFICULTY_MAP[q["difficulty"]],
                    "question_text": q["question"],
                    "answer": q["answer"],
                    "hints": Jsonb(q["hints"]),
                    "solution": q["solution"],
                    "common_mistakes": Jsonb(q["_common_mistakes"]),
                    "wrong_options": Jsonb(q["wrong_options"]),
                    "check_payload": Jsonb(q["check"]),
                    "is_probe": q["is_probe"],
                    "verified_by_code": q["verified_by_code"],
                })

            inserted = conn.execute(
                "SELECT COUNT(*) FROM polynomial_questions"
            ).fetchone()[0]
            if inserted != EXPECTED_QUESTION_COUNT:
                raise ValueError(
                    f"Post-insert count mismatch: expected {EXPECTED_QUESTION_COUNT}, "
                    f"found {inserted}"
                )

    print(f"\nIMPORT SUCCESSFUL: {EXPECTED_QUESTION_COUNT} questions inserted.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, psycopg.Error) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
