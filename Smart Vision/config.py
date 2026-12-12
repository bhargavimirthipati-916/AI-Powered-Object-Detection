"""Central configuration for the Smart Vision Assistant.

All settings live here so the rest of the code never hardcodes paths or limits.
Values can be overridden with environment variables (see .env.example).
No secrets are needed: the project uses no paid or external APIs.
"""

import os
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
BACKEND_DIR = BASE_DIR / "backend"
FRONTEND_DIR = BASE_DIR / "frontend"
TEMPLATES_DIR = FRONTEND_DIR / "templates"
STATIC_DIR = FRONTEND_DIR / "static"
KNOWLEDGE_BASE_DIR = BASE_DIR / "knowledge_base"
MODELS_DIR = BASE_DIR / "models"
DATA_DIR = BASE_DIR / "data"
UPLOADS_DIR = BASE_DIR / "uploads"


def _env_bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


# ---------------------------------------------------------------------------
# Server
# ---------------------------------------------------------------------------
HOST = os.getenv("SVA_HOST", "127.0.0.1")  # local only by default
PORT = int(os.getenv("SVA_PORT", "5000"))
DEBUG = _env_bool("SVA_DEBUG", False)

# ---------------------------------------------------------------------------
# Image upload validation
# ---------------------------------------------------------------------------
MAX_UPLOAD_MB = int(os.getenv("SVA_MAX_UPLOAD_MB", "8"))
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024
ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
ALLOWED_IMAGE_MIMETYPES = {"image/jpeg", "image/png", "image/webp"}
# Captured frames are processed in memory; set True only to keep copies for debugging.
SAVE_UPLOADS = _env_bool("SVA_SAVE_UPLOADS", False)

# ---------------------------------------------------------------------------
# AI thresholds (tuned in later phases)
# ---------------------------------------------------------------------------
# Detections below this confidence are dropped entirely.
DETECTION_MIN_CONFIDENCE = float(os.getenv("SVA_DET_MIN_CONF", "0.35"))
# Detections between MIN and this value are reported as "possibly ...".
DETECTION_CONFIDENT_THRESHOLD = float(os.getenv("SVA_DET_CONF", "0.60"))
# A box covering more than this fraction of the frame is called "close in the camera view"
# (an approximation from box size, NOT a distance measurement).
LARGE_OBJECT_AREA_RATIO = float(os.getenv("SVA_LARGE_AREA", "0.25"))
OCR_MIN_CONFIDENCE = float(os.getenv("SVA_OCR_MIN_CONF", "0.75"))

# ---------------------------------------------------------------------------
# Agent orchestration
# ---------------------------------------------------------------------------
MAX_AGENT_STEPS = 4

DISCLAIMER = (
    "This is an assistive prototype. It is not a replacement for a white cane, "
    "guide dog, or human assistance, and it cannot measure exact distances."
)
