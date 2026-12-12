"""Safety validation: the last check before anything is shown or spoken.

Rules (each one is reported in the response so the check is visible):
  1. evidence    - every object name in a generated sentence must exist in the detections.
  2. distance    - no exact distances ("3 metres", "2 ft", "5 steps away").
  3. assurance   - no unsafe promises ("the path is clear", "safe to cross", "guaranteed").
  4. priority    - high/medium hazards are spoken first.
  5. separation  - retrieved guidance is labelled "General tip", never mixed with visual facts.
  6. fallback    - if nothing useful is left, give an honest "I am not sure" message.
OCR text is quoted from the image ("The text says: ..."), so it is not rewritten here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import config
from backend.i18n import telugu as te
from backend.i18n.telugu import DISTANCE_TE_RE
from backend.vision.detector import COCO_CLASSES
from backend.vision.scene import PLURALS, SPOKEN_NAME

DISTANCE_RE = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:m|meters?|metres?|cm|centimet(?:er|re)s?|km|feet|foot|ft|inch(?:es)?|yards?|steps?|paces?)\b",
    re.IGNORECASE,
)
ASSURANCE_RE = re.compile(
    r"\b(?:path is clear|way is clear|road is clear|no obstacles?|nothing in (?:your|the) way|"
    r"(?:it is|it's) safe|safe to (?:cross|walk|go|proceed|move)|you can (?:cross|walk|go) now|"
    r"guarantee[ds]?|will not (?:hit|collide)|no danger|completely safe)\b",
    re.IGNORECASE,
)

# every way a class may be written in a sentence -> class label
_NAME_TO_LABEL: dict[str, str] = {}
for _label in COCO_CLASSES:
    for _form in {_label, SPOKEN_NAME.get(_label, _label), PLURALS.get(_label, _label + "s")}:
        _NAME_TO_LABEL[_form.lower()] = _label
_NAME_TO_LABEL.pop("tie", None)  # "tie" is ambiguous in prose; checked only via exact label
_NAME_RE = re.compile(r"\b(" + "|".join(sorted(map(re.escape, _NAME_TO_LABEL), key=len, reverse=True)) + r")\b", re.IGNORECASE)


@dataclass
class ValidationReport:
    checks: list[dict] = field(default_factory=list)
    removed: list[dict] = field(default_factory=list)

    def check(self, rule: str, passed: bool, detail: str) -> None:
        self.checks.append({"rule": rule, "passed": passed, "detail": detail})

    def to_dict(self) -> dict:
        return {"checks": self.checks, "removed": self.removed,
                "all_passed": all(c["passed"] for c in self.checks)}


def mentioned_labels(sentence: str) -> set[str]:
    return {_NAME_TO_LABEL[m.lower()] for m in _NAME_RE.findall(sentence)}


def filter_sentences(sentences: list[str], evidence: set[str], report: ValidationReport, source: str,
                     twins: list[str] | None = None) -> list[int]:
    """Return the indices of sentences that pass. `twins` are the Telugu versions;
    they are checked for exact distances too, and dropped together with their English twin."""
    kept = []
    for i, s in enumerate(sentences):
        twin = twins[i] if twins and i < len(twins) else ""
        unsupported = mentioned_labels(s) - evidence
        if unsupported:
            report.removed.append({"source": source, "sentence": s, "reason": f"objects not in evidence: {sorted(unsupported)}"})
            continue
        if DISTANCE_RE.search(s) or DISTANCE_TE_RE.search(twin):
            report.removed.append({"source": source, "sentence": s, "reason": "exact distance claim"})
            continue
        if ASSURANCE_RE.search(s):
            report.removed.append({"source": source, "sentence": s, "reason": "unsafe assurance"})
            continue
        kept.append(i)
    return kept


def _first_sentences(text: str, n: int = 2) -> str:
    return " ".join(re.split(r"(?<=[.!?])\s+", text.strip())[:n])


def _seg(text: str, lang: str) -> dict:
    return {"text": text, "lang": lang}


class SafetyValidator:
    def validate(self, draft: dict) -> dict:
        """`draft` keys: intent, hazards (message, message_te), sentences, sentences_te, text_lines,
        guidance (text, text_te), evidence_labels, notes, notes_te.

        English is validated; each Telugu sentence is kept or dropped together with its English twin.
        Returns the English answer, the Telugu answer and speech segments for both languages."""
        report = ValidationReport()
        evidence = set(draft.get("evidence_labels", []))

        def twins(key, n):
            t = list(draft.get(key, []))
            return t if len(t) == n else [""] * n

        hazards = draft.get("hazards", [])
        keep_h = filter_sentences([h["message"] for h in hazards], evidence, report, "hazard",
                                  [h.get("message_te", "") for h in hazards])
        kept_hazards = [hazards[i] for i in keep_h]
        sentences = draft.get("sentences", [])
        sentences_te = twins("sentences_te", len(sentences))
        keep_s = filter_sentences(sentences, evidence, report, "scene", sentences_te)
        notes = draft.get("notes", [])
        notes_te = twins("notes_te", len(notes))
        keep_n = filter_sentences(notes, evidence, report, "note", notes_te)

        removed_by = {r["reason"].split(":")[0] for r in report.removed}
        report.check("evidence", "objects not in evidence" not in removed_by,
                     f"{len(evidence)} detected label(s) used as evidence")
        report.check("distance", "exact distance claim" not in removed_by, "no exact distances stated")
        report.check("assurance", "unsafe assurance" not in removed_by, "no guarantees of safety stated")

        urgent = [h for h in kept_hazards if h["level"] in ("high", "medium")]
        report.check("priority", True, f"{len(urgent)} urgent hazard(s) placed first")

        guidance = draft.get("guidance", [])
        tips_en, tips_te = [], []
        for g in guidance[:1]:  # one short tip is enough for audio
            tips_en.append(f"General tip, not from the camera: {_first_sentences(g['text'])}")
            if g.get("text_te"):
                tips_te.append(f"{te.MESSAGES['tip_prefix']} {_first_sentences(g['text_te'])}")
        report.check("separation", True, f"{len(guidance)} guidance passage(s) labelled as general advice")

        text_lines = draft.get("text_lines", [])
        ocr_text = ". ".join(text_lines) + "." if text_lines else ""
        ocr_lang = "te" if te.has_telugu(ocr_text) else "en"
        notes_first = draft.get("intent") == "read"  # "No readable text" comes before scene context

        en: list[dict] = [_seg(h["message"], "en") for h in urgent]
        tel: list[dict] = [_seg(h.get("message_te") or h["message"], "te") for h in urgent]
        if notes_first:
            en += [_seg(notes[i], "en") for i in keep_n]
            tel += [_seg(notes_te[i] or notes[i], "te") for i in keep_n]
        en += [_seg(sentences[i], "en") for i in keep_s]
        tel += [_seg(sentences_te[i] or sentences[i], "te") for i in keep_s]
        if ocr_text:
            en.append(_seg("The text says: " + ocr_text, "en"))
            # the words found in the image are read in their own language
            tel += [_seg(te.MESSAGES["text_says"], "te"), _seg(ocr_text, ocr_lang)]
        if not notes_first:
            en += [_seg(notes[i], "en") for i in keep_n]
            tel += [_seg(notes_te[i] or notes[i], "te") for i in keep_n]
        en += [_seg(t, "en") for t in tips_en]
        tel += [_seg(t, "te") for t in tips_te]

        fallback = not en
        if fallback:
            en = [_seg("I am not sure what is in this view. Please try again with better light or a steadier camera.", "en")]
            tel = [_seg(te.MESSAGES["fallback"], "te")]
        report.check("fallback", True, "fallback message used" if fallback else "answer has supported content")

        if kept_hazards:
            en.append(_seg("Please confirm with your cane, guide dog or another person.", "en"))
            tel.append(_seg(te.MESSAGES["confirm"], "te"))

        return {
            "answer": " ".join(x["text"] for x in en),
            "answer_te": " ".join(x["text"] for x in tel),
            "speech": {"en": en, "te": tel},
            "hazards": kept_hazards,
            "sentences": [sentences[i] for i in keep_s],
            "notes": [notes[i] for i in keep_n],
            "tips": tips_en,
            "report": report.to_dict(),
            "disclaimer": config.DISCLAIMER,
            "disclaimer_te": te.MESSAGES["disclaimer"],
        }
