"""Telugu (తెలుగు) sentence templates.

Each function mirrors one English template in backend/vision/scene.py or the orchestrator,
using the same evidence (label, count, position, confidence, size in view).
"""

from __future__ import annotations

import re

# label -> (singular, plural)
NAMES: dict[str, tuple[str, str]] = {
    "person": ("వ్యక్తి", "వ్యక్తులు"), "bicycle": ("సైకిల్", "సైకిళ్లు"), "car": ("కారు", "కార్లు"),
    "motorcycle": ("మోటార్ సైకిల్", "మోటార్ సైకిళ్లు"), "airplane": ("విమానం", "విమానాలు"),
    "bus": ("బస్సు", "బస్సులు"), "train": ("రైలు", "రైళ్లు"), "truck": ("ట్రక్కు", "ట్రక్కులు"),
    "boat": ("పడవ", "పడవలు"), "traffic light": ("ట్రాఫిక్ లైట్", "ట్రాఫిక్ లైట్లు"),
    "fire hydrant": ("ఫైర్ హైడ్రెంట్", "ఫైర్ హైడ్రెంట్లు"), "stop sign": ("స్టాప్ గుర్తు", "స్టాప్ గుర్తులు"),
    "parking meter": ("పార్కింగ్ మీటర్", "పార్కింగ్ మీటర్లు"), "bench": ("బెంచీ", "బెంచీలు"),
    "bird": ("పక్షి", "పక్షులు"), "cat": ("పిల్లి", "పిల్లులు"), "dog": ("కుక్క", "కుక్కలు"),
    "horse": ("గుర్రం", "గుర్రాలు"), "sheep": ("గొర్రె", "గొర్రెలు"), "cow": ("ఆవు", "ఆవులు"),
    "elephant": ("ఏనుగు", "ఏనుగులు"), "bear": ("ఎలుగుబంటి", "ఎలుగుబంట్లు"), "zebra": ("జీబ్రా", "జీబ్రాలు"),
    "giraffe": ("జిరాఫీ", "జిరాఫీలు"), "backpack": ("బ్యాక్‌ప్యాక్", "బ్యాక్‌ప్యాక్‌లు"),
    "umbrella": ("గొడుగు", "గొడుగులు"), "handbag": ("హ్యాండ్‌బ్యాగ్", "హ్యాండ్‌బ్యాగ్‌లు"), "tie": ("టై", "టైలు"),
    "suitcase": ("సూట్‌కేస్", "సూట్‌కేసులు"), "frisbee": ("ఫ్రిస్బీ", "ఫ్రిస్బీలు"), "skis": ("స్కీలు", "స్కీలు"),
    "snowboard": ("స్నోబోర్డ్", "స్నోబోర్డులు"), "sports ball": ("బంతి", "బంతులు"),
    "kite": ("గాలిపటం", "గాలిపటాలు"), "baseball bat": ("బేస్‌బాల్ బ్యాట్", "బేస్‌బాల్ బ్యాట్లు"),
    "baseball glove": ("బేస్‌బాల్ గ్లోవ్", "బేస్‌బాల్ గ్లోవ్‌లు"), "skateboard": ("స్కేట్‌బోర్డ్", "స్కేట్‌బోర్డులు"),
    "surfboard": ("సర్ఫ్‌బోర్డ్", "సర్ఫ్‌బోర్డులు"), "tennis racket": ("టెన్నిస్ రాకెట్", "టెన్నిస్ రాకెట్లు"),
    "bottle": ("సీసా", "సీసాలు"), "wine glass": ("వైన్ గ్లాస్", "వైన్ గ్లాసులు"), "cup": ("కప్పు", "కప్పులు"),
    "fork": ("ఫోర్క్", "ఫోర్కులు"), "knife": ("కత్తి", "కత్తులు"), "spoon": ("చెంచా", "చెంచాలు"),
    "bowl": ("గిన్నె", "గిన్నెలు"), "banana": ("అరటిపండు", "అరటిపండ్లు"), "apple": ("ఆపిల్", "ఆపిల్ పండ్లు"),
    "sandwich": ("శాండ్‌విచ్", "శాండ్‌విచ్‌లు"), "orange": ("నారింజ", "నారింజలు"), "broccoli": ("బ్రోకలీ", "బ్రోకలీ"),
    "carrot": ("క్యారెట్", "క్యారెట్లు"), "hot dog": ("హాట్ డాగ్", "హాట్ డాగ్‌లు"), "pizza": ("పిజ్జా", "పిజ్జాలు"),
    "donut": ("డోనట్", "డోనట్లు"), "cake": ("కేక్", "కేకులు"), "chair": ("కుర్చీ", "కుర్చీలు"),
    "couch": ("సోఫా", "సోఫాలు"), "potted plant": ("కుండీలో మొక్క", "కుండీ మొక్కలు"), "bed": ("మంచం", "మంచాలు"),
    "dining table": ("టేబుల్", "టేబుళ్లు"), "toilet": ("టాయిలెట్", "టాయిలెట్లు"), "tv": ("టీవీ", "టీవీలు"),
    "laptop": ("ల్యాప్‌టాప్", "ల్యాప్‌టాప్‌లు"), "mouse": ("మౌస్", "మౌస్‌లు"), "remote": ("రిమోట్", "రిమోట్లు"),
    "keyboard": ("కీబోర్డ్", "కీబోర్డులు"), "cell phone": ("ఫోన్", "ఫోన్లు"),
    "microwave": ("మైక్రోవేవ్", "మైక్రోవేవ్‌లు"), "oven": ("ఓవెన్", "ఓవెన్లు"), "toaster": ("టోస్టర్", "టోస్టర్లు"),
    "sink": ("సింక్", "సింకులు"), "refrigerator": ("ఫ్రిజ్", "ఫ్రిజ్‌లు"), "book": ("పుస్తకం", "పుస్తకాలు"),
    "clock": ("గడియారం", "గడియారాలు"), "vase": ("పూలకుండీ", "పూలకుండీలు"), "scissors": ("కత్తెర", "కత్తెరలు"),
    "teddy bear": ("టెడ్డీ బేర్", "టెడ్డీ బేర్లు"), "hair drier": ("హెయిర్ డ్రైయర్", "హెయిర్ డ్రైయర్లు"),
    "toothbrush": ("టూత్‌బ్రష్", "టూత్‌బ్రష్‌లు"),
}

POSITIONS = {"on the left": "ఎడమ వైపు", "ahead": "ముందు", "on the right": "కుడి వైపు"}

CLOSE_ONE = "అది కెమెరా దృశ్యంలో దగ్గరగా ఉన్నట్లు కనిపిస్తోంది."
CLOSE_GROUP = "వాటిలో కనీసం ఒకటి కెమెరా దృశ్యంలో దగ్గరగా ఉన్నట్లు కనిపిస్తోంది."
CLOSE_GROUP_PEOPLE = "వారిలో కనీసం ఒకరు కెమెరా దృశ్యంలో దగ్గరగా ఉన్నట్లు కనిపిస్తోంది."

MESSAGES = {
    "no_objects": "ఈ దృశ్యంలో ఏ వస్తువునూ నమ్మకంగా గుర్తించలేకపోయాను.",
    "low_confidence": "నా నమ్మకం తక్కువగా ఉంది, కాబట్టి ఈ వివరణను జాగ్రత్తగా పరిగణించండి.",
    "no_text": "ఈ చిత్రంలో చదవగలిగే అక్షరాలు ఏవీ కనబడలేదు.",
    "no_hazards": ("వాహనాలు, పదునైన వస్తువులు లేదా దగ్గరగా కనిపించే వస్తువులు ఏవీ ఈ దృశ్యంలో నేను గుర్తించలేదు. "
                   "నేను గుర్తించలేని వస్తువులు ఇంకా ఉండవచ్చు."),
    "no_guidance": "దాని గురించి నా స్థానిక సమాచారంలో సూచనలు లేవు.",
    "need_image": "దయచేసి ముందుగా కెమెరాను ప్రారంభించి ఒక చిత్రాన్ని తీయండి.",
    "agent_failed": "ఒక భాగం పని పూర్తి చేయలేకపోయింది, కాబట్టి ఫలితం అసంపూర్తిగా ఉండవచ్చు.",
    "text_says": "అక్షరాలు ఇలా ఉన్నాయి:",
    "tip_prefix": "సాధారణ సూచన, కెమెరా నుండి కాదు:",
    "confirm": "దయచేసి మీ తెల్ల కర్ర, గైడ్ డాగ్ లేదా మరొక వ్యక్తి సహాయంతో నిర్ధారించుకోండి.",
    "fallback": ("ఈ దృశ్యంలో ఏముందో నాకు ఖచ్చితంగా తెలియడం లేదు. దయచేసి మంచి వెలుతురులో, "
                 "కెమెరాను స్థిరంగా పట్టుకుని మళ్లీ ప్రయత్నించండి."),
    "disclaimer": ("ఇది సహాయక నమూనా (ప్రోటోటైప్) మాత్రమే. ఇది తెల్ల కర్ర, గైడ్ డాగ్ లేదా మనుషుల సహాయానికి "
                   "ప్రత్యామ్నాయం కాదు. ఇది ఖచ్చితమైన దూరాలను కొలవలేదు."),
}

TELUGU_RE = re.compile(r"[ఀ-౿]")
# exact-distance phrases in Telugu (digits followed by a unit)
DISTANCE_TE_RE = re.compile(r"\d+(?:[.,]\d+)?\s*(?:మీటర్|మీ\.|సెం\.?\s?మీ|సెంటీమీటర్|అడుగు|అడుగుల|అడుగులు|కి\.?\s?మీ|కిలోమీటర్)")


def has_telugu(text: str) -> bool:
    return bool(TELUGU_RE.search(text or ""))


def name(label: str, n: int = 1) -> str:
    sing, plur = NAMES.get(label, (label, label))
    return sing if n == 1 else plur


def skipped_text(n: int) -> str:
    return f"స్పష్టంగా లేని {n} అక్షర భాగాలను వదిలేశాను."


def _where(objs) -> str:
    counts: dict[str, int] = {}
    for o in objs:
        counts[o.position] = counts.get(o.position, 0) + 1
    return ", ".join(f"{POSITIONS[p]} {c}" for p, c in counts.items())


def _count_phrase(label: str, n: int) -> str:
    if label == "person":
        return f"{n} మంది వ్యక్తులు"
    return f"{n} {name(label, n)}"


def group_sentence(label: str, objs, certain: bool, more: bool) -> str:
    """Telugu twin of scene._describe_group."""
    n = len(objs)
    person = label == "person"
    same_place = len({o.position for o in objs}) == 1
    pos = POSITIONS[objs[0].position]
    if certain:
        if n == 1:
            s = f"{pos} ఒక {name(label)} {'కనిపిస్తున్నారు' if person else 'కనిపిస్తోంది'}."
        elif same_place:
            s = f"{pos} {_count_phrase(label, n)} {'కనిపిస్తున్నారు' if person else 'కనిపిస్తున్నాయి'}."
        else:
            s = f"{_count_phrase(label, n)} {'కనిపిస్తున్నారు' if person else 'కనిపిస్తున్నాయి'}: {_where(objs)}."
    else:
        if n == 1:
            thing = f"మరొక {name(label)}" if more else f"ఒక {name(label)}"
            s = f"బహుశా {pos} {thing} ఉండవచ్చు."
        else:
            thing = f"మరో {_count_phrase(label, n)}" if more else _count_phrase(label, n)
            s = f"బహుశా {pos} {thing} ఉండవచ్చు." if same_place else f"బహుశా {thing} ఉండవచ్చు: {_where(objs)}."
    if any(o.large for o in objs):
        s += " " + (CLOSE_ONE if n == 1 else CLOSE_GROUP_PEOPLE if person else CLOSE_GROUP)
    return s


def other_kinds(rest: int) -> str:
    return f"ఇంకా {rest} రకాల ఇతర వస్తువులు కూడా గుర్తించబడ్డాయి."


def hazard_message(kind: str, o) -> str:
    """Telugu twin of scene.find_hazards messages. kind: vehicle|vehicle_close|sharp|close|animal|traffic."""
    pos = POSITIONS[o.position]
    nm = name(o.label)
    maybe = "" if o.certain else "బహుశా "
    seen = "కనిపిస్తోంది" if o.certain else "ఉండవచ్చు"
    if kind == "vehicle_close":
        return f"జాగ్రత్త: {maybe}{pos} ఒక {nm} కెమెరా దృశ్యంలో దగ్గరగా ఉన్నట్లు కనిపిస్తోంది."
    if kind == "vehicle":
        return f"జాగ్రత్త: {maybe}{pos} ఒక {nm} {seen}."
    if kind == "sharp":
        return f"జాగ్రత్త: {maybe}{pos} {nm} అనే పదునైన వస్తువు {seen}. చేయి చాపేటప్పుడు జాగ్రత్తగా ఉండండి."
    if kind == "close":
        return f"జాగ్రత్త: {maybe}ముందు ఒక {nm} కెమెరా దృశ్యంలో దగ్గరగా ఉన్నట్లు కనిపిస్తోంది."
    if kind == "animal":
        return f"{maybe}{pos} ఒక {nm} {seen}."
    if kind == "traffic":
        return f"{maybe}{pos} ఒక {nm} {seen}. దాని స్థితిని (రంగును) నేను నమ్మకంగా చెప్పలేను."
    raise ValueError(kind)
