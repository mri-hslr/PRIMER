from __future__ import annotations

import os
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
PORT = int(os.getenv("PORT", "5050"))
HOST = os.getenv("HOST", "127.0.0.1")
