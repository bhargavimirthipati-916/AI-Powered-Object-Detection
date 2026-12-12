"""Orchestrator: understands the request, plans agent steps, runs them, adapts, validates.

Workflow for every request:
  1. classify the intent (button task or free text / voice command),
  2. build an initial plan of agent steps,
  3. run steps one at a time (at most config.MAX_AGENT_STEPS tool calls),
     and after each step look at the result and change the plan if needed, e.g.
       - hazards found          -> add the RAG agent to fetch matching safety guidance
       - no objects recognised  -> add the RAG agent to fetch camera tips
       - no text found by OCR   -> add Vision + Scene agents to say what IS visible,
                                   then the RAG agent for reading tips
  4. compose a draft answer from the collected evidence,
  5. send the draft through the Safety Validation Agent,
  6. return the answer plus a trace showing every decision.
"""

from __future__ import annotations

import logging
import re
import time
from collections import deque
from dataclasses import dataclass

import numpy as np

import config
from backend.i18n import telugu as te
from backend.agents.agents import (Agent, AccessibilityRAGAgent, OCRAgent, SceneUnderstandingAgent,
                                   VisionAgent)
from backend.safety.validator import SafetyValidator
from backend.tools.registry import Context

log = logging.getLogger("orchestrator")

INTENTS = ("describe", "read", "hazards", "ask")
IMAGE_INTENTS = {"describe", "read", "hazards"}

_KEYWORDS = [
    ("read", r"\b(read|text|label|sign|written|writing|letters?|words?|menu|document|page|ocr)\b"),
    ("hazards", r"\b(danger\w*|hazard\w*|safe|unsafe|obstacles?|in my way|careful|block\w*|cross\w*|traffic|warn\w*)\b"),
    ("describe", r"\b(describe|scene|see|around|surround\w*|look|objects?|what(?:'s| is) (?:in front|here|this|there)|front of me|view)\b"),
    ("ask", r"\b(how|why|tip|tips|help|advice|should|explain|emergency|what can you)\b"),
]


# "how do I read a label?" is a question about reading, not a request to read now.
_QUESTION_START = re.compile(r"^(how|why|when|where|should|what should|what can you|tips?|advice)\b")

# Telugu keywords. Telugu letters carry vowel signs that regex \b does not treat as word
# characters, so these are plain substring matches on word stems. Order matters:
# a question ("లేబుల్ ఎలా చదవాలి?" = how do I read a label?) wins over "read".
_TE_KEYWORDS = [
    ("ask", ("ఎలా", "ఎందుకు", "ఏం చేయాలి", "ఏమి చేయాలి", "సూచన", "సలహా", "అత్యవసర", "ఏం చేయగల", "ఏమి చేయగల")),
    ("read", ("చదువు", "చదివి", "చదవ", "అక్షరా", "టెక్స్ట్", "రీడ్", "లేబుల్", "బోర్డు")),
    ("hazards", ("ప్రమాద", "సురక్షిత", "అడ్డ", "దాట", "వాహన", "ట్రాఫిక్", "హెచ్చరిక", "డేంజర్")),
    ("describe", ("వివరించ", "కనిపిస్త", "కనబడ", "చుట్టూ", "ఏముంది", "ఏం ఉంది", "ఏమి ఉంది", "దృశ్య", "చూడు",
                  "డిస్క్రైబ్", "సీన్")),
]


@dataclass
class Step:
    agent: Agent
    reason: str


def classify_intent(task: str | None, query: str, has_image: bool) -> tuple[str, str]:
    """Return (intent, explanation)."""
    if task in INTENTS:
        return task, f"button/command selected '{task}'"
    text = (query or "").lower().strip()
    if te.has_telugu(text):
        for intent, words in _TE_KEYWORDS:
            for w in words:
                if w in text:
                    return intent, f"Telugu keyword '{w}' in request"
    m = _QUESTION_START.match(text)
    if m:
        return "ask", f"request starts with '{m.group(0)}', a general question"
    for intent, pattern in _KEYWORDS:
        m = re.search(pattern, text)
        if m:
            return intent, f"keyword '{m.group(0)}' in request"
    if has_image:
        return "describe", "no keyword matched; an image was given, so describe it"
    return "ask", "no keyword matched and no image; treat as a general question"


class Orchestrator:
    def __init__(self, max_steps: int = config.MAX_AGENT_STEPS):
        self.max_steps = max_steps
        self.validator = SafetyValidator()

    # -- planning ----------------------------------------------------------
    def initial_plan(self, intent: str) -> list[Step]:
        if intent == "describe":
            return [Step(VisionAgent(), "find objects in the image"),
                    Step(SceneUnderstandingAgent(), "turn detections into a spoken description")]
        if intent == "read":
            return [Step(OCRAgent(), "user wants text read aloud")]
        if intent == "hazards":
            return [Step(VisionAgent(), "find objects that could be hazards"),
                    Step(SceneUnderstandingAgent(), "check positions and size in view for hazard cues")]
        return [Step(AccessibilityRAGAgent("question"), "answer a general question from the knowledge base")]

    def adapt(self, intent: str, agent: Agent, result, ctx: Context, queue: deque, notes: list[str]) -> str | None:
        """Look at a finished step and decide whether the plan should change."""
        rag_queued = any(isinstance(s.agent, AccessibilityRAGAgent) for s in queue)
        if isinstance(agent, SceneUnderstandingAgent) and result.ok and not rag_queued:
            scene = ctx.results["scene"]
            urgent = [h for h in scene.hazards if h.level in ("high", "medium")]
            if urgent or (intent == "hazards" and ctx.query):
                queue.append(Step(AccessibilityRAGAgent("hazards" if urgent else "question"),
                                  "hazard found: fetch matching safety guidance" if urgent
                                  else "fetch guidance for the user's safety question"))
                return "added Accessibility/RAG Agent"
            if scene.uncertain:
                ctx.query = ctx.query or "low confidence camera tips light steady"
                queue.append(Step(AccessibilityRAGAgent("question"), "nothing recognised confidently: fetch camera tips"))
                return "added Accessibility/RAG Agent for camera tips"
        if isinstance(agent, OCRAgent) and result.ok and not ctx.results["ocr"]["lines"]:
            notes.append(("No readable text was found in this image.", te.MESSAGES["no_text"]))
            queue.extend([
                Step(VisionAgent(), "no text found: check what is visible instead"),
                Step(SceneUnderstandingAgent(), "describe what is visible to help aim the camera"),
                Step(AccessibilityRAGAgent("reading_tips"), "fetch tips for reading text"),
            ])
            return "no text: added Vision, Scene and RAG agents"
        return None

    # -- execution ---------------------------------------------------------
    def handle(self, task: str | None = None, query: str = "", image: np.ndarray | None = None,
               lang: str = "en") -> dict:
        t0 = time.perf_counter()
        ctx = Context(image=image, query=(query or "").strip())
        intent, why = classify_intent(task, ctx.query, ctx.has_image)
        trace = [{"step": 0, "agent": "Orchestrator", "action": "classify_intent",
                  "detail": f"intent={intent} ({why}), answer language={lang}"}]

        if intent in IMAGE_INTENTS and not ctx.has_image:
            return self._finish(intent, ctx, trace, [("Please start the camera and capture an image first.",
                                                      te.MESSAGES["need_image"])], t0, lang, ok=False)

        queue = deque(self.initial_plan(intent))
        trace.append({"step": 0, "agent": "Orchestrator", "action": "plan",
                      "detail": " -> ".join(s.agent.name for s in queue)})
        notes: list[tuple[str, str]] = []  # (English, Telugu)
        step = 0
        while queue and step < self.max_steps:
            item = queue.popleft()
            step += 1
            result = item.agent.run(ctx)
            entry = {"step": step, "agent": item.agent.name, "action": item.agent.tool, "reason": item.reason,
                     "ok": result.ok, "detail": result.summary, "ms": round(result.ms, 1)}
            trace.append(entry)
            log.info("step %s %s ok=%s %s", step, item.agent.name, result.ok, result.summary)
            if not result.ok:
                notes.append((f"{item.agent.name} could not complete: {result.summary}.", te.MESSAGES["agent_failed"]))
                # drop steps that depend on a failed detector
                if isinstance(item.agent, VisionAgent):
                    queue = deque(s for s in queue if not isinstance(s.agent, SceneUnderstandingAgent))
                continue
            change = self.adapt(intent, item.agent, result, ctx, queue, notes)
            if change:
                entry["plan_change"] = change
        if queue:
            trace.append({"step": step, "agent": "Orchestrator", "action": "stop",
                          "detail": f"step limit {self.max_steps} reached; skipped {len(queue)} step(s)"})
        return self._finish(intent, ctx, trace, notes, t0, lang)

    # -- answer ------------------------------------------------------------
    def _finish(self, intent, ctx: Context, trace, notes, t0, lang="en", ok=True) -> dict:
        scene = ctx.results.get("scene")
        detections = ctx.results.get("detections", [])
        ocr = ctx.results.get("ocr")
        guidance = ctx.results.get("guidance", [])

        pairs: list[tuple[str, str]] = []  # (English sentence, Telugu twin)
        hazards = [h.to_dict() for h in scene.hazards] if scene else []
        if scene:
            # A single object already announced as an urgent hazard is not repeated
            # in the description (keeps audio short).
            urgent_labels = {h["label"] for h in hazards if h["level"] in ("high", "medium")}
            pairs = [(s, t) for s, t, m in zip(scene.sentences, scene.sentences_te, scene.sentence_meta)
                     if not (m.get("label") in urgent_labels and m.get("count") == 1 and m.get("certain"))]
        if intent == "hazards" and scene:
            if not [h for h in hazards if h["level"] in ("high", "medium")]:
                notes.insert(0, ("I did not detect any vehicles, sharp objects or objects that look close in this view. "
                                 "Objects I cannot recognise may still be present.", te.MESSAGES["no_hazards"]))
            pairs = pairs[:2]
        if ocr and ocr["skipped"]:
            n = ocr["skipped"]
            notes.append((f"{n} piece{'s' if n > 1 else ''} of text {'were' if n > 1 else 'was'} too unclear to read "
                          f"and {'were' if n > 1 else 'was'} skipped.", te.skipped_text(n)))
        if intent == "ask" and not guidance:
            notes.append(("I do not have guidance on that in my local knowledge base.", te.MESSAGES["no_guidance"]))

        draft = {
            "intent": intent,
            "evidence_labels": [d.label for d in detections],
            "hazards": hazards,
            "sentences": [p[0] for p in pairs],
            "sentences_te": [p[1] for p in pairs],
            "text_lines": [l.text for l in ocr["lines"]] if ocr else [],
            "guidance": [p.to_dict(s) for p, s in guidance],
            "notes": [n[0] for n in notes],
            "notes_te": [n[1] for n in notes],
        }
        validated = self.validator.validate(draft)
        trace.append({"step": len([t for t in trace if t.get("ok") is not None]) + 1,
                      "agent": "Safety Validation Agent", "action": "validate",
                      "ok": validated["report"]["all_passed"],
                      "detail": f"{len(validated['report']['checks'])} checks, "
                                f"{len(validated['report']['removed'])} sentence(s) removed"})
        return {
            "ok": ok,
            "intent": intent,
            "lang": lang,
            "answer": validated["answer"],
            "answer_te": validated["answer_te"],
            # what the browser should speak, in the chosen language, segment by segment
            "speech": validated["speech"]["te" if lang == "te" else "en"],
            "hazards": validated["hazards"],
            "description": " ".join(validated["sentences"]),
            "objects": scene.to_dict()["objects"] if scene else [],
            "text": {"lines": [l.to_dict() for l in ocr["lines"]], "full": "\n".join(l.text for l in ocr["lines"]),
                     "skipped_low_confidence": ocr["skipped"]} if ocr else None,
            "guidance": draft["guidance"],
            "notes": validated["notes"],
            "safety": validated["report"],
            "trace": trace,
            "steps_used": len([t for t in trace if t.get("ok") is not None and t["agent"] != "Safety Validation Agent"]),
            "max_steps": self.max_steps,
            "disclaimer": validated["disclaimer"],
            "disclaimer_te": validated["disclaimer_te"],
            "total_ms": round((time.perf_counter() - t0) * 1000, 1),
        }
