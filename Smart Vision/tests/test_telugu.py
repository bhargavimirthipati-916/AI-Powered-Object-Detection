"""Telugu (తెలుగు) answers, intents, knowledge base and API."""

import io

from backend.agents.orchestrator import Orchestrator, classify_intent
from backend.i18n import telugu as te
from backend.rag.retriever import get_retriever
from backend.safety.validator import SafetyValidator
from backend.vision.detector import COCO_CLASSES, Detection
from backend.vision.scene import analyze_scene
from tests.conftest import ASSETS


def test_every_coco_class_has_telugu_name():
    assert set(COCO_CLASSES) <= set(te.NAMES)
    assert all(te.has_telugu(s) and te.has_telugu(p) for s, p in te.NAMES.values())


def test_every_knowledge_passage_has_telugu_version():
    missing = [(p.source, p.section) for p in get_retriever().passages if not p.text_te]
    assert missing == []


def test_scene_has_aligned_telugu_sentences(bus_image):
    from backend.vision.detector import get_detector
    dets, _ = get_detector().detect(bus_image)
    h, w = bus_image.shape[:2]
    scene = analyze_scene(dets, w, h)
    assert len(scene.sentences_te) == len(scene.sentences)
    assert all(te.has_telugu(s) for s in scene.sentences_te)
    assert "బస్సు" in " ".join(scene.sentences_te)
    assert all(hz.message_te and te.has_telugu(hz.message_te) for hz in scene.hazards)


def test_low_confidence_telugu_is_hedged():
    scene = analyze_scene([Detection("chair", 0.45, (10, 10, 100, 100))], 640, 480)
    assert scene.sentences_te[0].startswith("బహుశా")


def test_telugu_intents():
    assert classify_intent(None, "దృశ్యాన్ని వివరించు", True)[0] == "describe"
    assert classify_intent(None, "నా ముందు ఏముంది", True)[0] == "describe"
    assert classify_intent(None, "ఈ అక్షరాలు చదువు", True)[0] == "read"
    assert classify_intent(None, "రోడ్డు దాటడం సురక్షితమా", True)[0] == "hazards"
    assert classify_intent(None, "మందుల లేబుల్ ఎలా చదవాలి", False)[0] == "ask"


def test_telugu_retrieval():
    r = get_retriever()
    assert r.search("అత్యవసర పరిస్థితిలో ఏం చేయాలి")[0][0].section == "Emergencies"
    assert r.search("రోడ్డు ఎలా దాటాలి")[0][0].section == "Crossing a road"
    assert r.search("ఈ రోజు వాతావరణం ఎలా ఉంది") == []


def test_orchestrator_telugu_answer(bus_image):
    out = Orchestrator().handle("describe", "", bus_image, lang="te")
    assert out["lang"] == "te"
    assert out["answer_te"].startswith("జాగ్రత్త")
    assert all(seg["lang"] == "te" for seg in out["speech"])
    assert te.MESSAGES["confirm"] in out["answer_te"]
    assert out["answer"].startswith("Caution")  # English is always returned too


def test_telugu_read_keeps_english_text_in_english(text_image):
    out = Orchestrator().handle(None, "ఈ అక్షరాలు చదువు", text_image, lang="te")
    assert out["intent"] == "read"
    assert out["speech"][0] == {"text": te.MESSAGES["text_says"], "lang": "te"}
    assert out["speech"][1]["lang"] == "en" and "Platform" in out["speech"][1]["text"]


def test_validator_drops_telugu_twin_with_english_and_telugu_distance():
    out = SafetyValidator().validate({
        "evidence_labels": ["person"],
        "sentences": ["A person is visible ahead.", "A dog is visible on the left.", "A person is visible on the right."],
        "sentences_te": ["ముందు ఒక వ్యక్తి కనిపిస్తున్నారు.", "ఎడమ వైపు ఒక కుక్క కనిపిస్తోంది.",
                         "కుడి వైపు 3 మీటర్ల దూరంలో ఒక వ్యక్తి ఉన్నారు."],
    })
    assert "కుక్క" not in out["answer_te"]          # dropped with its English twin (no dog detected)
    assert "మీటర్" not in out["answer_te"]          # Telugu exact distance removed
    assert out["answer_te"] == "ముందు ఒక వ్యక్తి కనిపిస్తున్నారు."


def test_api_lang_field(client):
    data = {"image": (io.BytesIO((ASSETS / "zidane.jpg").read_bytes()), "z.jpg", "image/jpeg"),
            "task": "describe", "lang": "te"}
    d = client.post("/api/assist", data=data, content_type="multipart/form-data").get_json()
    assert d["lang"] == "te" and "వ్యక్తులు" in d["answer_te"]
    bad = client.post("/api/assist", data={"query": "hi", "lang": "fr"})
    assert bad.status_code == 400
