"""Tools the orchestrator can call.

Every tool has the same shape: `tool(ctx) -> ToolResult`, where `ctx` is the shared
working memory of one request (image, user query, and results of earlier steps).
Tools wrap real models; when a model is unavailable they return ok=False with the reason.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable

import numpy as np

from backend.rag.retriever import expand_labels, get_retriever
from backend.vision.detector import ModelUnavailableError, get_detector
from backend.vision.ocr import OCRUnavailableError, get_ocr_engine
from backend.vision.scene import analyze_scene


@dataclass
class Context:
    image: np.ndarray | None = None
    query: str = ""
    results: dict = field(default_factory=dict)

    @property
    def has_image(self) -> bool:
        return self.image is not None


@dataclass
class ToolResult:
    ok: bool
    summary: str
    data: dict = field(default_factory=dict)
    ms: float = 0.0


def detect_objects(ctx: Context) -> ToolResult:
    if not ctx.has_image:
        return ToolResult(False, "no image provided")
    try:
        dets, ms = get_detector().detect(ctx.image)
    except ModelUnavailableError as exc:
        return ToolResult(False, str(exc))
    ctx.results["detections"] = dets
    labels = sorted({d.label for d in dets})
    return ToolResult(True, f"{len(dets)} object(s): {', '.join(labels) or 'none'}",
                      {"detections": [d.to_dict() for d in dets]}, ms)


def describe_scene(ctx: Context) -> ToolResult:
    if "detections" not in ctx.results:
        return ToolResult(False, "needs detect_objects first")
    start = time.perf_counter()
    h, w = ctx.image.shape[:2]
    analysis = analyze_scene(ctx.results["detections"], w, h)
    ctx.results["scene"] = analysis
    return ToolResult(True, f"{len(analysis.sentences)} sentence(s), {len(analysis.hazards)} hazard cue(s)",
                      analysis.to_dict(), (time.perf_counter() - start) * 1000)


def read_text(ctx: Context) -> ToolResult:
    if not ctx.has_image:
        return ToolResult(False, "no image provided")
    try:
        lines, skipped, ms = get_ocr_engine().read(ctx.image)
    except OCRUnavailableError as exc:
        return ToolResult(False, str(exc))
    ctx.results["ocr"] = {"lines": lines, "skipped": skipped}
    return ToolResult(True, f"{len(lines)} line(s) read, {skipped} low-confidence piece(s) skipped",
                      {"lines": [l.to_dict() for l in lines], "skipped_low_confidence": skipped}, ms)


def retrieve_guidance(ctx: Context) -> ToolResult:
    start = time.perf_counter()
    query = ctx.results.get("guidance_query") or ctx.query
    hits = get_retriever().search(query) if query else []
    ctx.results["guidance"] = hits
    return ToolResult(True, f"{len(hits)} relevant passage(s) for '{query[:60]}'",
                      {"query": query, "passages": [p.to_dict(s) for p, s in hits]},
                      (time.perf_counter() - start) * 1000)


def hazard_guidance_query(ctx: Context) -> str:
    scene = ctx.results.get("scene")
    labels = [h.label for h in scene.hazards] if scene else []
    return expand_labels(labels)


TOOLS: dict[str, Callable[[Context], ToolResult]] = {
    "detect_objects": detect_objects,
    "describe_scene": describe_scene,
    "read_text": read_text,
    "retrieve_guidance": retrieve_guidance,
}
