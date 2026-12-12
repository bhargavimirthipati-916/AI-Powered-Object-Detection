"""Evidence-based scene description and hazard cues.

Everything here is computed from real detector output:
  * position  = where the box centre sits horizontally (left / ahead / right of the view)
  * "close"   = the box covers a large share of the frame. This is a rough visual cue,
                NOT a distance measurement, and it is always worded that way.
  * certainty = model confidence; weak detections are said as "possibly ...".

No object, direction, distance or action is ever added that the model did not report.
"""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass, field

import config
from backend.i18n import telugu as te
from backend.vision.detector import Detection

PLURALS = {
    "person": "people", "bus": "buses", "knife": "knives", "couch": "couches",
    "sandwich": "sandwiches", "wine glass": "wine glasses", "sheep": "sheep",
    "skis": "pairs of skis", "scissors": "pairs of scissors", "mouse": "mice",
    "hair drier": "hair driers", "toothbrush": "toothbrushes", "bench": "benches",
    "cell phone": "phones", "tv": "TVs", "dining table": "tables", "potted plant": "potted plants",
}
SPOKEN_NAME = {"tv": "TV", "dining table": "table", "cell phone": "phone"}

VEHICLES = {"car", "bus", "truck", "motorcycle", "bicycle", "train"}
SHARP = {"knife", "scissors"}
ANIMALS = {"dog", "horse", "cow", "sheep", "bear", "elephant", "cat"}
TRAFFIC_INFO = {"traffic light", "stop sign"}

MAX_GROUPS_SPOKEN = 5


def name(label: str) -> str:
    return SPOKEN_NAME.get(label, label)


def plural(label: str, n: int) -> str:
    if n == 1:
        return name(label)
    return PLURALS.get(label, name(label) + "s")


def article(word: str) -> str:
    return "an" if word[:1].lower() in "aeiou" else "a"


@dataclass
class ObjectInfo:
    label: str
    confidence: float
    certain: bool
    position: str  # "on the left", "ahead", "on the right"
    area_ratio: float
    large: bool
    box: list[int]

    def to_dict(self) -> dict:
        return {
            "label": self.label, "confidence": round(self.confidence, 3), "certain": self.certain,
            "position": self.position, "area_ratio": round(self.area_ratio, 3),
            "large_in_view": self.large, "box": self.box,
        }


@dataclass
class Hazard:
    level: str  # "high" | "medium" | "low"
    message: str
    label: str
    message_te: str = ""  # same warning in Telugu

    def to_dict(self) -> dict:
        return {"level": self.level, "message": self.message, "label": self.label, "message_te": self.message_te}


@dataclass
class SceneAnalysis:
    objects: list[ObjectInfo] = field(default_factory=list)
    sentences: list[str] = field(default_factory=list)
    sentences_te: list[str] = field(default_factory=list)  # Telugu twin of each sentence
    # one entry per sentence: which label it covers, how many, and whether confident
    sentence_meta: list[dict] = field(default_factory=list)
    hazards: list[Hazard] = field(default_factory=list)
    uncertain: bool = False

    @property
    def description(self) -> str:
        return " ".join(self.sentences)

    def to_dict(self) -> dict:
        return {
            "description": self.description,
            "sentences": self.sentences,
            "sentences_te": self.sentences_te,
            "objects": [o.to_dict() for o in self.objects],
            "hazards": [h.to_dict() for h in self.hazards],
            "uncertain": self.uncertain,
        }


def position_of(box, width: int) -> str:
    cx = (box[0] + box[2]) / 2 / width
    if cx < 1 / 3:
        return "on the left"
    if cx > 2 / 3:
        return "on the right"
    return "ahead"


def to_object_info(det: Detection, width: int, height: int) -> ObjectInfo:
    x1, y1, x2, y2 = det.box
    area = (x2 - x1) * (y2 - y1) / float(width * height)
    return ObjectInfo(
        label=det.label,
        confidence=det.confidence,
        certain=det.confidence >= config.DETECTION_CONFIDENT_THRESHOLD,
        position=position_of(det.box, width),
        area_ratio=area,
        large=area >= config.LARGE_OBJECT_AREA_RATIO,
        box=list(det.box),
    )


def _where(objs: list[ObjectInfo]) -> str:
    positions: "OrderedDict[str, int]" = OrderedDict()
    for o in objs:
        positions[o.position] = positions.get(o.position, 0) + 1
    if len(positions) == 1:
        return next(iter(positions))  # "ahead", "on the left"
    parts = [f"{c} {p}" for p, c in positions.items()]
    return ", ".join(parts[:-1]) + " and " + parts[-1]


def _describe_group(label: str, objs: list[ObjectInfo], certain: bool, more: bool = False) -> str:
    """One sentence for objects sharing a label and certainty level.

    `more=True` means confident objects of this label were already mentioned,
    so uncertain extras are phrased as "Possibly 1 more person ...".
    """
    n = len(objs)
    noun = plural(label, n)
    if certain:
        if n == 1:
            sentence = f"{article(noun).capitalize()} {noun} is visible {objs[0].position}"
        elif len(set(o.position for o in objs)) == 1:
            sentence = f"{n} {noun} are visible {objs[0].position}"
        else:
            sentence = f"{n} {noun} are visible: {_where(objs)}"
    else:
        count = f"{n} more" if more else (article(noun) if n == 1 else str(n))
        sentence = f"Possibly {count} {noun} {_where(objs)}"
    if any(o.large for o in objs):
        sentence += ", and it appears close in the camera view" if n == 1 else "; at least one appears close in the camera view"
    return sentence + "."


def find_hazards(objects: list[ObjectInfo]) -> list[Hazard]:
    """Cautious, evidence-based hazard cues. Never claims distance or collision risk."""
    hazards: list[Hazard] = []
    seen = set()
    for o in sorted(objects, key=lambda x: x.area_ratio, reverse=True):
        noun = name(o.label)
        thing = f"{article(noun)} {noun}" if o.certain else f"possibly {article(noun)} {noun}"
        key = (o.label, o.position)
        if key in seen:
            continue
        if o.label in VEHICLES:
            if o.large:
                msg = f"Caution: {thing} appears close in the camera view, {o.position}."
            else:
                msg = f"Caution: {thing} is visible {o.position}."
            hazards.append(Hazard("high", msg, o.label, te.hazard_message("vehicle_close" if o.large else "vehicle", o)))
        elif o.label in SHARP:
            hazards.append(Hazard("medium", f"Caution: {thing}, a sharp object, is visible {o.position}. Take care when reaching.", o.label,
                                  te.hazard_message("sharp", o)))
        elif o.large and o.position == "ahead":
            hazards.append(Hazard("medium", f"Caution: {thing} appears close in the camera view, ahead.", o.label,
                                  te.hazard_message("close", o)))
        elif o.label in ANIMALS:
            hazards.append(Hazard("low", f"{thing[0].upper() + thing[1:]} is visible {o.position}.", o.label,
                                  te.hazard_message("animal", o)))
        elif o.label in TRAFFIC_INFO:
            hazards.append(Hazard("low", f"{thing[0].upper() + thing[1:]} is visible {o.position}. I cannot reliably tell its state.", o.label,
                                  te.hazard_message("traffic", o)))
        else:
            continue
        seen.add(key)
    order = {"high": 0, "medium": 1, "low": 2}
    hazards.sort(key=lambda h: order[h.level])
    return hazards


def analyze_scene(detections: list[Detection], width: int, height: int) -> SceneAnalysis:
    objects = [to_object_info(d, width, height) for d in detections]
    analysis = SceneAnalysis(objects=objects)
    analysis.hazards = find_hazards(objects)

    if not objects:
        analysis.uncertain = True
        analysis.sentences = ["I could not confidently identify any objects in this view."]
        analysis.sentences_te = [te.MESSAGES["no_objects"]]
        analysis.sentence_meta = [{"label": None}]
        return analysis

    groups: "OrderedDict[tuple[str, bool], list[ObjectInfo]]" = OrderedDict()
    # largest objects first: they are usually the most relevant in the view
    for o in sorted(objects, key=lambda x: x.area_ratio, reverse=True):
        groups.setdefault((o.label, o.certain), []).append(o)

    # confident groups first, then the uncertain ones
    ordered = sorted(groups.items(), key=lambda kv: not kv[0][1])
    certain_labels = {label for (label, certain) in groups if certain}
    for (label, certain), objs in ordered[:MAX_GROUPS_SPOKEN]:
        more = (not certain) and label in certain_labels
        analysis.sentences.append(_describe_group(label, objs, certain, more))
        analysis.sentences_te.append(te.group_sentence(label, objs, certain, more))
        analysis.sentence_meta.append({"label": label, "count": len(objs), "certain": certain})
    rest = len(ordered) - MAX_GROUPS_SPOKEN
    if rest > 0:
        analysis.sentence_meta.append({"label": None})
        analysis.sentences_te.append(te.other_kinds(rest))
        analysis.sentences.append(f"{rest} other kind{'s' if rest > 1 else ''} of object {'are' if rest > 1 else 'is'} also detected.")

    if not any(o.certain for o in objects):
        analysis.uncertain = True
        analysis.sentence_meta.append({"label": None})
        analysis.sentences_te.append(te.MESSAGES["low_confidence"])
        analysis.sentences.append("My confidence is low, so please treat this description with care.")
    return analysis
