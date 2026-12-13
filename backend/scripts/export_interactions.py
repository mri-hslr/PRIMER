"""Export privacy-reduced interaction features for offline analysis."""
from __future__ import annotations

import argparse
import csv
import hashlib
import hmac
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(ROOT / "backend"))

from psycopg.rows import dict_row
from core.db import connection


def export(path: str, salt: str) -> int:
    if len(salt) < 16:
        raise ValueError("PRIMER_EXPORT_SALT must contain at least 16 characters")
    with connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute("""
            SELECT user_id, concept_id, response, difficulty, predicted_p_correct,
                   mastery_before, mastery_after, action, response_time_ms,
                   hints_used, update_weight, low_confidence, misconception,
                   learn_mult, features, session_id, answered_at
            FROM interactions ORDER BY answered_at, id
        """)
        rows = cur.fetchall()
    fields = ["student_hash", "concept_id", "response", "difficulty", "predicted_p_correct",
              "mastery_before", "mastery_after", "action", "response_time_ms", "hints_used",
              "update_weight", "low_confidence", "misconception", "learn_mult", "features",
              "session_id", "answered_at"]
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            row["student_hash"] = hmac.new(salt.encode(), str(row.pop("user_id")).encode(), hashlib.sha256).hexdigest()
            row["features"] = str(row.get("features") or {})
            row["session_id"] = str(row["session_id"]) if row["session_id"] else ""
            writer.writerow({key: row.get(key) for key in fields})
    return len(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", help="CSV output path")
    args = parser.parse_args()
    salt = os.environ.get("PRIMER_EXPORT_SALT", "")
    print(f"Exported {export(args.output, salt)} rows")


if __name__ == "__main__":
    main()
