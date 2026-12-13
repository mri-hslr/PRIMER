"""Bounded, user-scoped tutoring agent with deterministic offline fallback."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from config import GROQ_MODEL, TUTOR_CONFIG
from core.grading import normalize_answer
from core.misconceptions import fix_for_tag
from core.db import connection
from core.repository import (
    get_active_assignment_in_transaction, get_assignment_for_grading_in_transaction,
    get_learning_records_in_transaction, get_session_summary,
    lock_student, log_agent_run, consume_chat_rate_limit,
)
from core.learning import get_learning_map, get_or_create_suggested_assignment
from core.service import get_hint

PROMPT_PATH = Path(__file__).parent / "prompts" / "tutor_system.txt"
SYSTEM_PROMPT = PROMPT_PATH.read_text(encoding="utf-8")

TOOL_DEFINITIONS = [
    {"type":"function","function":{"name":"get_learner_state","description":"Get the signed-in learner's concept status.","parameters":{"type":"object","properties":{},"additionalProperties":False}}},
    {"type":"function","function":{"name":"get_next_step","description":"Get the next adaptive decision without answer keys.","parameters":{"type":"object","properties":{"concept_id":{"type":"string"}},"additionalProperties":False}}},
    {"type":"function","function":{"name":"get_hint","description":"Reveal one hint for the learner's active assignment.","parameters":{"type":"object","properties":{},"additionalProperties":False}}},
    {"type":"function","function":{"name":"explain_misconception","description":"Explain a known misconception tag.","parameters":{"type":"object","properties":{"tag":{"type":"string"}},"required":["tag"],"additionalProperties":False}}},
    {"type":"function","function":{"name":"get_session_summary","description":"Get the current or most recent session summary.","parameters":{"type":"object","properties":{},"additionalProperties":False}}},
]


def _active_private_assignment(user_id):
    with connection() as conn:
        user_id = lock_student(conn, user_id)
        public = get_active_assignment_in_transaction(conn, user_id)
        if not public:
            return None
        private = get_assignment_for_grading_in_transaction(conn, user_id, public["assignment_id"])
        return private


def _tool(name, args, user_id):
    args = args if isinstance(args, dict) else {}
    if name == "get_learner_state":
        return [{"concept_id": x["concept_id"], "status": x["status"], "estimated_understanding_now": x.get("estimated_understanding_now")} for x in get_learning_map(user_id)]
    if name == "get_next_step":
        assignment = get_or_create_suggested_assignment(user_id, args.get("concept_id"))
        if "session" in assignment:
            return {"action":"STOP", "reason":assignment["session"].get("end_reason")}
        with connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT action, reason FROM decision_logs WHERE user_id=%s ORDER BY created_at DESC,id DESC LIMIT 1", (user_id,))
            decision = cur.fetchone()
        action = decision[0] if decision else "NORMAL"
        reason = (decision[1] or {}).get("reason_text") if decision else assignment.get("reason")
        return {"action":action, "concept_id":assignment["concept_id"], "difficulty":assignment["difficulty"], "reason":reason}
    if name == "get_hint":
        assignment = _active_private_assignment(user_id)
        if not assignment:
            return {"available":False,"message":"There is no active question right now."}
        result = get_hint(user_id, assignment["assignment_id"])
        return result
    if name == "explain_misconception":
        tag = args.get("tag")
        if not isinstance(tag, str) or len(tag) > 160:
            raise ValueError("invalid tag")
        text = fix_for_tag(tag)
        if not text:
            return {"known":False,"message":"I don't have a saved explanation for that pattern yet."}
        return {"known":True,"text":text}
    if name == "get_session_summary":
        with connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM practice_sessions WHERE user_id=%s ORDER BY started_at DESC LIMIT 1", (user_id,))
                row = cur.fetchone()
        return get_session_summary(user_id, str(row[0])) if row else {"message":"No practice session yet."}
    raise ValueError("unknown tool")


def _response_message(response):
    choices = response.get("choices") if isinstance(response, dict) else getattr(response, "choices", None)
    if not choices:
        raise ValueError("model returned no choices")
    message = choices[0].get("message") if isinstance(choices[0], dict) else getattr(choices[0], "message", None)
    return message


def _get(message, key, default=None):
    return message.get(key, default) if isinstance(message, dict) else getattr(message, key, default)


def _blocked_leak(reply: str, assignment: dict | None) -> bool:
    if not assignment:
        return False
    normalized_reply = normalize_answer(reply)
    answer = normalize_answer(assignment.get("answer") or "")
    solution = normalize_answer(assignment.get("solution") or "")
    return bool((answer and len(answer) >= 1 and answer in normalized_reply)
                or (solution and len(solution) >= 12 and solution in normalized_reply))


def _fallback(message: str, state: list[dict], assignment: dict | None) -> str:
    focus = next((x for x in state if x.get("status") in {"needs_reinforcement", "learning"}), None)
    if assignment:
        return "Let’s work through the question one step at a time. What part feels familiar, and what could you try first?"
    if focus:
        return f"We can practise {focus['concept_id'].split('.')[-1].replace('_', ' ')} next. What do you already know about it?"
    return "I’m here to help you think it through. What have you tried so far?"


def _at_most_five_sentences(reply: str) -> str:
    sentences = re.findall(r"[^.!?]+[.!?]+|[^.!?]+$", reply.strip())
    return " ".join(sentence.strip() for sentence in sentences[:5])


def chat(user_id: int, message: str, client, *, clock=time.monotonic) -> dict:
    if not consume_chat_rate_limit(user_id, TUTOR_CONFIG.chat_rate_limit_calls, TUTOR_CONFIG.chat_rate_limit_window_seconds):
        raise RuntimeError("RATE_LIMITED")
    started = clock()
    fallback, guarded = False, False
    suggested_action = None
    private = _active_private_assignment(user_id)
    state = get_learning_map(user_id)
    tools_called = []
    try:
        if client is None:
            raise RuntimeError("LLM unavailable")
        messages = [{"role":"system","content":SYSTEM_PROMPT},{"role":"user","content":message}]
        reply = None
        for _ in range(TUTOR_CONFIG.agent_max_tool_calls + 1):
            response = client.chat.completions.create(
                model=GROQ_MODEL, messages=messages,
                tools=TOOL_DEFINITIONS, tool_choice="auto", timeout=TUTOR_CONFIG.agent_timeout_seconds,
            )
            msg = _response_message(response)
            calls = _get(msg, "tool_calls", []) or []
            if not calls:
                reply = _get(msg, "content")
                break
            if len(tools_called) + len(calls) > TUTOR_CONFIG.agent_max_tool_calls:
                raise ValueError("tool-call limit exceeded")
            messages.append({"role":"assistant","content":_get(msg,"content"),"tool_calls":calls})
            for call in calls:
                fn = _get(call, "function", {})
                name = _get(fn, "name")
                raw_args = _get(fn, "arguments", "{}")
                args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
                result = _tool(name, args, user_id)
                tools_called.append(name)
                if name == "get_next_step" and isinstance(result, dict):
                    suggested_action = result.get("action")
                call_id = _get(call, "id", "")
                messages.append({"role":"tool","tool_call_id":call_id,"name":name,"content":json.dumps(result, ensure_ascii=False)})
        if not isinstance(reply, str) or not reply.strip():
            raise ValueError("invalid final response")
        reply = _at_most_five_sentences(reply)
    except Exception:
        fallback = True
        reply = _fallback(message, state, private)
    if _blocked_leak(reply, private):
        guarded = True
        reply = "I can help with the steps, but I won’t give away the answer. Which part would you like to work through first?"
    assignment_id = private.get("assignment_id") if private else None
    try:
        log_agent_run(user_id, assignment_id, tools_called, fallback, guarded, int((clock()-started)*1000))
    except Exception:
        # A logging outage must not prevent the deterministic response.
        pass
    return {"reply":reply,"suggested_action":suggested_action,"tools_called":tools_called,"fallback_used":fallback,"guard_triggered":guarded}
