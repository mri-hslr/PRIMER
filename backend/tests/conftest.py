from __future__ import annotations

import os
import sys
from pathlib import Path


BACKEND_DIR = str(Path(__file__).resolve().parents[1])
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

# Test requests must never inherit a developer or deployment signing key.
os.environ["JWT_SECRET"] = "pytest-only-dummy-secret-value-at-least-32-bytes"
