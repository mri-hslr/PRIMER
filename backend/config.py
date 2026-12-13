from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from core.bkt_parameters import BKT_MODEL

# ============================================================
# PATHS
# ============================================================
APP_DIR = Path(__file__).resolve().parent            # backend/
PROJECT_ROOT = APP_DIR.parent                         # project root
DATA_FILE = PROJECT_ROOT / "data" / "student_interactions.csv"
QUESTIONS_FILE = PROJECT_ROOT / "data" / "questions.json"
FRONTEND_STATIC_DIR = PROJECT_ROOT / "frontend" / "dist"
# ============================================================
# BKT PARAMETERS (legacy aliases; the versioned artifact is authoritative)
# ============================================================
P_L0 = BKT_MODEL.global_parameters.l0
P_T = BKT_MODEL.global_parameters.t
P_G = BKT_MODEL.global_parameters.g
P_S = BKT_MODEL.global_parameters.s
BKT_MODEL_VERSION = BKT_MODEL.model_version

# ============================================================
# SKILL PROGRESSION
# ============================================================
SKILL_ORDER = ["poly.division.addition_subtraction"]

# ============================================================
# GROQ / LLM CONFIG
# ============================================================
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
DATABASE_URL = os.getenv("DATABASE_URL")
FRONTEND_ORIGINS = tuple(
    origin.strip().rstrip("/")
    for origin in os.getenv(
        "FRONTEND_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
)
FLASK_DEBUG = os.getenv("FLASK_DEBUG", "false").strip().lower() in {"1", "true", "yes"}
PORT = int(os.getenv("PORT", "5051"))
HOST = os.getenv("HOST", "127.0.0.1")


@dataclass(frozen=True)
class TutorConfig:
    """Central defaults for the tutor's interpretable decision rules."""

    # Existing policy thresholds; these are unvalidated heuristics.
    remediate_threshold: float = 0.40
    practice_threshold: float = 0.70
    medium_difficulty_threshold: float = 0.85
    mastery_threshold: float = 0.85

    # These partial-credit values are unvalidated heuristics.
    hint_weights: tuple[float, ...] = (1.0, 0.6, 0.35, 0.15)
    # Time thresholds and multipliers are unvalidated heuristics.
    use_time_signals: bool = True
    fallback_response_median_ms: int = 20_000
    max_valid_response_ms: int = 1_800_000
    fast_response_floor_ms: int = 2_500
    fast_response_median_fraction: float = 0.25
    fast_correct_weight: float = 0.8
    time_history_limit: int = 10
    slow_response_floor_ms: int = 90_000
    slow_response_median_multiple: float = 3.0
    slow_correct_weight: float = 0.9

    # Misconception and step-back thresholds are unvalidated heuristics.
    misconception_window: int = 6
    misconception_remediation_count: int = 2
    misconception_step_back_count: int = 3
    wrong_streak_step_back_count: int = 3
    step_back_cooldown_questions: int = 8
    step_back_return_correct_streak: int = 2
    step_back_max_questions: int = 4
    adaptive_history_limit: int = 10

    # Spacing and learner-speed values are unvalidated heuristics.
    decay_per_day: float = 0.02
    review_peak_threshold: float = 0.8
    review_effective_threshold: float = 0.6
    review_cooldown_questions: int = 4
    review_assignment_history: int = 10
    learn_prior_sigma: float = 0.5
    learn_grid_size: int = 15
    learn_min_interactions: int = 5
    learn_history_limit: int = 100
    learn_mult_min: float = 0.5
    learn_mult_max: float = 2.0

    # Session timing and question caps are safety/product limits.
    session_idle_minutes: int = 30
    max_questions_per_session: int = 30
    # Session thresholds and summary counts are unvalidated heuristics.
    session_recent_answers: int = 5
    session_min_correct: int = 4
    session_reachable_mastery_threshold: float = 0.6
    session_stop_mastery_threshold: float = 0.8
    session_summary_top_misconceptions: int = 3
    session_summary_next_concepts: int = 3

    # Agent and rate limits are safety limits.
    agent_max_tool_calls: int = 4
    agent_timeout_seconds: int = 10
    chat_rate_limit_calls: int = 20
    chat_rate_limit_window_seconds: int = 300


TUTOR_CONFIG = TutorConfig()
