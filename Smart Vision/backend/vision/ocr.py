"""Text reading (OCR) with RapidOCR (PP-OCR models run through ONNX Runtime, CPU).

The OCR models ship inside the `rapidocr-onnxruntime` package (~15 MB), so nothing
extra is downloaded. Text pieces on the same line are merged so they read naturally.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass

import numpy as np

import config


class OCRUnavailableError(RuntimeError):
    pass


@dataclass
class OCRLine:
    text: str
    confidence: float
    box: list[int]  # x1, y1, x2, y2

    def to_dict(self) -> dict:
        return {"text": self.text, "confidence": round(self.confidence, 3), "box": self.box}


class OCREngine:
    def __init__(self):
        self._engine = None
        self._lock = threading.Lock()
        self.load_error: str | None = None

    def _load(self):
        if self._engine is None:
            try:
                from rapidocr_onnxruntime import RapidOCR

                self._engine = RapidOCR()
            except Exception as exc:
                self.load_error = str(exc)
                raise OCRUnavailableError(f"OCR engine failed to load: {exc}") from exc
        return self._engine

    @property
    def available(self) -> bool:
        try:
            import rapidocr_onnxruntime  # noqa: F401
            return True
        except Exception:
            return False

    def read(self, image_bgr: np.ndarray, min_confidence: float | None = None) -> tuple[list[OCRLine], int, float]:
        """Return (merged lines, number of low-confidence pieces skipped, milliseconds)."""
        min_conf = config.OCR_MIN_CONFIDENCE if min_confidence is None else min_confidence
        engine = self._load()
        start = time.perf_counter()
        with self._lock:
            result, _ = engine(image_bgr)
        elapsed = (time.perf_counter() - start) * 1000
        pieces, skipped = [], 0
        for quad, text, score in result or []:
            score = float(score)
            text = str(text).strip()
            if not text:
                continue
            if score < min_conf:
                skipped += 1
                continue
            xs = [p[0] for p in quad]
            ys = [p[1] for p in quad]
            pieces.append(OCRLine(text, score, [int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys))]))
        return merge_lines(pieces), skipped, elapsed


def merge_lines(pieces: list[OCRLine]) -> list[OCRLine]:
    """Join pieces whose vertical centres overlap into one line, ordered left to right."""
    pieces = sorted(pieces, key=lambda p: (p.box[1] + p.box[3]) / 2)
    lines: list[list[OCRLine]] = []
    for p in pieces:
        cy = (p.box[1] + p.box[3]) / 2
        if lines:
            last = lines[-1]
            ly1 = min(q.box[1] for q in last)
            ly2 = max(q.box[3] for q in last)
            if ly1 <= cy <= ly2:
                last.append(p)
                continue
        lines.append([p])
    merged = []
    for group in lines:
        group.sort(key=lambda p: p.box[0])
        merged.append(OCRLine(
            " ".join(p.text for p in group),
            min(p.confidence for p in group),
            [min(p.box[0] for p in group), min(p.box[1] for p in group),
             max(p.box[2] for p in group), max(p.box[3] for p in group)],
        ))
    return merged


_engine: OCREngine | None = None


def get_ocr_engine() -> OCREngine:
    global _engine
    if _engine is None:
        _engine = OCREngine()
    return _engine
