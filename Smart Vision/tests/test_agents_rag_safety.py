"""Orchestrator, RAG and safety-validation tests."""

from backend.agents.orchestrator import Orchestrator, classify_intent
from backend.rag.retriever import expand_labels, get_retriever, tokenize
from backend.safety.validator import SafetyValidator, mentioned_labels


# ---------------------------------------------------------------- RAG
def test_knowledge_base_loads():
    assert len(get_retriever().passages) >= 20


def test_retrieval_is_relevant():
    hits = get_retriever().search("how do I cross the road safely")
    assert hits and hits[0][0].section == "Crossing a road"
    hits = get_retriever().search(expand_labels(["knife"]))
    assert hits and hits[0][0].section == "Sharp objects"


def test_retrieval_returns_nothing_for_unrelated_query():
    assert get_retriever().search("what is the weather today") == []


def test_tokenizer_stems_plurals():
    assert tokenize("The vehicles are nearby") == ["vehicle", "nearby"]


# ---------------------------------------------------------------- safety validator
def test_validator_removes_unsupported_object():
    out = SafetyValidator().validate({
        "evidence_labels": ["person"],
        "sentences": ["A person is visible ahead.", "A dog is visible on the left."],
    })
    assert "dog" not in out["answer"]
    assert out["report"]["removed"][0]["reason"].startswith("objects not in evidence")
    assert not out["report"]["all_passed"]


def test_validator_blocks_distances_and_assurances():
    out = SafetyValidator().validate({
        "evidence_labels": ["car"],
        "sentences": ["A car is 3 metres away.", "The path is clear.", "A car is visible ahead."],
    })
    assert out["answer"].startswith("A car is visible ahead.")
    reasons = {r["reason"] for r in out["report"]["removed"]}
    assert {"exact distance claim", "unsafe assurance"} <= reasons


def test_validator_puts_hazards_first_and_labels_guidance():
    out = SafetyValidator().validate({
        "evidence_labels": ["bus", "person"],
        "sentences": ["A person is visible ahead."],
        "hazards": [{"level": "high", "message": "Caution: a bus is visible on the left.", "label": "bus"}],
        "guidance": [{"text": "Stop and listen before moving. More text.", "title": "t", "section": "s"}],
    })
    assert out["answer"].startswith("Caution: a bus")
    assert "General tip, not from the camera" in out["answer"]
    assert "cane" in out["answer"]


def test_validator_fallback_when_empty():
    out = SafetyValidator().validate({"evidence_labels": []})
    assert "not sure" in out["answer"]


def test_mentioned_labels_maps_plurals():
    assert mentioned_labels("3 people and two tables") == {"person", "dining table"}


# ---------------------------------------------------------------- orchestrator
def test_intent_classification():
    assert classify_intent(None, "please read the text", True)[0] == "read"
    assert classify_intent(None, "how do I read a medicine label", False)[0] == "ask"
    assert classify_intent(None, "is it safe to cross", True)[0] == "hazards"
    assert classify_intent(None, "describe the scene", True)[0] == "describe"
    assert classify_intent(None, "hmm", True)[0] == "describe"
    assert classify_intent("read", "", True)[0] == "read"


def test_describe_flow_adds_rag_when_hazard(bus_image):
    r = Orchestrator().handle("describe", "", bus_image)
    agents = [t["agent"] for t in r["trace"]]
    assert agents.count("Accessibility/RAG Agent") == 1
    assert agents[-1] == "Safety Validation Agent"
    assert r["steps_used"] <= r["max_steps"] == 4
    assert r["answer"].startswith("Caution:")
    assert any("plan_change" in t for t in r["trace"])


def test_read_flow_with_text(text_image):
    r = Orchestrator().handle("read", "", text_image)
    assert "platform" in r["answer"].lower()
    assert r["steps_used"] == 1


def test_read_flow_without_text_adapts(blank_image):
    r = Orchestrator().handle("read", "", blank_image)
    tools = [t.get("action") for t in r["trace"]]
    assert tools[2:6] == ["read_text", "detect_objects", "describe_scene", "retrieve_guidance"]
    assert r["steps_used"] == 4
    assert r["answer"].startswith("No readable text was found")


def test_image_task_without_image_is_refused():
    r = Orchestrator().handle("describe", "", None)
    assert not r["ok"]
    assert "capture an image" in r["answer"]


def test_question_without_image():
    r = Orchestrator().handle(None, "what should I do in an emergency", None)
    assert r["intent"] == "ask" and "112" in r["answer"]


def test_hazard_check_with_no_hazards_never_says_clear(zidane_image):
    r = Orchestrator(max_steps=4).handle("hazards", "", zidane_image)
    assert "clear" not in r["answer"].lower()
