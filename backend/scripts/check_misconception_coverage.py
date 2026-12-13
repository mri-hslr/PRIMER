from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from core.grading import grade_answer
from core.misconceptions import load_misconception_fixes, match_misconception


def main() -> int:
    pools = ROOT / "content" / "question_pools"
    fixes = load_misconception_fixes()
    failed = False
    print("pool | tagged wrong options | matched tags | invalid options")
    for path in sorted(pools.glob("*.json")):
        questions = json.loads(path.read_text(encoding="utf-8"))
        total = matched = invalid = 0
        for question in questions:
            for option in question.get("wrong_options", []) or []:
                total += 1
                text = option.get("text")
                tag = option.get("misconception")
                check = question.get("check")
                if not isinstance(text, str) or not isinstance(tag, str) or not isinstance(check, dict):
                    invalid += 1
                    failed = True
                    continue
                if grade_answer(text, check):
                    print(f"ERROR {path.name} {question.get('id')}: wrong option grades correct")
                    invalid += 1
                    failed = True
                    continue
                if match_misconception(text, [option], check) != tag:
                    print(f"ERROR {path.name} {question.get('id')}: wrong option did not match its tag {tag!r}")
                    invalid += 1
                    failed = True
                    continue
                if tag not in fixes:
                    print(f"ERROR {path.name} {question.get('id')}: missing fix for {tag!r}")
                    invalid += 1
                    failed = True
                    continue
                matched += 1
        print(f"{path.name} | {total} | {matched} | {invalid}")
    print(f"distinct tags covered: {len(fixes)}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
