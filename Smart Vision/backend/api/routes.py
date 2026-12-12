"""HTTP API.

GET  /api/health   - backend, model and knowledge-base status
POST /api/assist   - main endpoint: multipart form with optional `image` file,
                     optional `task` (describe | read | hazards | ask) and optional `query` text.
                     Runs the agent orchestrator and returns the validated answer.
POST /api/detect   - raw object detections for an image (for testing / transparency)
POST /api/ocr      - raw OCR lines for an image (for testing / transparency)
"""

from __future__ import annotations

import logging
import time
import uuid

from flask import Blueprint, jsonify, request
from pydantic import ValidationError

import config
from backend.agents.orchestrator import Orchestrator
from backend.api.schemas import AssistRequest
from backend.rag.retriever import get_retriever
from backend.vision.detector import ModelUnavailableError, get_detector
from backend.vision.image_io import ImageValidationError, load_image_from_bytes
from backend.vision.ocr import OCRUnavailableError, get_ocr_engine

log = logging.getLogger("api")
api = Blueprint("api", __name__, url_prefix="/api")
orchestrator = Orchestrator()


def error(message: str, status: int = 400):
    return jsonify({"ok": False, "error": message}), status


def read_image(required: bool):
    """Return a decoded image from the `image` form field, or None if absent and optional."""
    file = request.files.get("image")
    if file is None or not file.filename:
        if required:
            raise ImageValidationError("No image was sent. Capture an image first.")
        return None
    data = file.read()
    image = load_image_from_bytes(data, filename=file.filename, mimetype=file.mimetype)
    if config.SAVE_UPLOADS:
        (config.UPLOADS_DIR / f"{int(time.time())}_{uuid.uuid4().hex[:8]}.jpg").write_bytes(data)
    return image


@api.get("/health")
def health():
    det = get_detector()
    kb = get_retriever()
    return jsonify({
        "ok": True,
        "backend": "running",
        "detector": {"available": det.available, "model": det.model_path.name,
                     "loaded": det._session is not None},
        "ocr": {"available": get_ocr_engine().available},
        "knowledge_base": {"passages": len(kb.passages)},
        "max_agent_steps": config.MAX_AGENT_STEPS,
        "disclaimer": config.DISCLAIMER,
    })


@api.post("/assist")
def assist():
    try:
        req = AssistRequest(task=request.form.get("task"), query=request.form.get("query", ""),
                            lang=request.form.get("lang"))
    except ValidationError as exc:
        return error("Invalid request: " + "; ".join(e["msg"] for e in exc.errors()))
    try:
        image = read_image(required=False)
    except ImageValidationError as exc:
        return error(str(exc))
    result = orchestrator.handle(task=req.task, query=req.query, image=image, lang=req.lang)
    log.info("assist intent=%s steps=%s ms=%s", result["intent"], result["steps_used"], result["total_ms"])
    return jsonify(result), (200 if result["ok"] else 400)


@api.post("/detect")
def detect():
    try:
        image = read_image(required=True)
        dets, ms = get_detector().detect(image)
    except ImageValidationError as exc:
        return error(str(exc))
    except ModelUnavailableError as exc:
        return error(str(exc), 503)
    return jsonify({"ok": True, "detections": [d.to_dict() for d in dets], "ms": round(ms, 1),
                    "image_size": [image.shape[1], image.shape[0]]})


@api.post("/ocr")
def ocr():
    try:
        image = read_image(required=True)
        lines, skipped, ms = get_ocr_engine().read(image)
    except ImageValidationError as exc:
        return error(str(exc))
    except OCRUnavailableError as exc:
        return error(str(exc), 503)
    return jsonify({"ok": True, "lines": [l.to_dict() for l in lines], "skipped_low_confidence": skipped,
                    "ms": round(ms, 1)})
