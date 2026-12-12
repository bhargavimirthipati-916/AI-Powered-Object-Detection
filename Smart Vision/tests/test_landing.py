"""Landing page tests.

The landing page quotes real model output for tests/assets/bus.jpg. These tests
re-run the models and fail if the page quotes a number or sentence the project no
longer produces, so the page cannot drift into invented claims.
"""

import re

import cv2

import config
from tests.conftest import ASSETS

LANDING = config.TEMPLATES_DIR / "landing.html"
LANDING_JS = config.STATIC_DIR / "landing" / "landing.js"
IMG = config.STATIC_DIR / "landing" / "img"


def test_routes(client):
    r = client.get("/")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "What’s in front" in html and 'href="/app"' in html
    assert client.get("/app").status_code == 200
    for f in ("landing/landing.css", "landing/landing.js", "landing/scrollcraft.js",
              "landing/scrollcraft.css", "landing/img/sharp.webp"):
        assert client.get(f"/static/{f}").status_code == 200, f


def test_quoted_detections_are_real():
    from backend.vision.detector import get_detector

    dets, _ms = get_detector().detect(cv2.imread(str(ASSETS / "bus.jpg")))
    real = {f"{d.label} {d.confidence:.2f}" for d in dets}
    html = LANDING.read_text(encoding="utf-8")
    quoted = set(re.findall(r">((?:bus|person) 0\.\d\d)", html))
    assert quoted, "no detection labels found on the page"
    assert quoted <= real, f"page quotes detections the model does not produce: {quoted - real}"
    assert "0.54" in html and any(d.confidence < config.DETECTION_CONFIDENT_THRESHOLD for d in dets)


def test_spoken_lines_are_real_output():
    from backend.agents.orchestrator import Orchestrator

    js = LANDING_JS.read_text(encoding="utf-8")
    orch = Orchestrator()
    bus = cv2.imread(str(ASSETS / "bus.jpg"))
    describe = orch.handle("describe", None, bus, lang="te")
    read = orch.handle("read", None, bus)
    blurred = orch.handle("describe", None, cv2.imread(str(IMG / "blur.webp")))

    hazard = "Caution: a bus appears close in the camera view, ahead."
    people = "3 people are visible: 1 on the left, 1 on the right and 1 ahead. Possibly 1 more person on the left."
    for sentence in (hazard, people, "Please confirm with your cane, guide dog or another person."):
        assert sentence in describe["answer"]
        assert sentence in js
    assert describe["answer_te"].split(".")[0] in js  # the Telugu hazard sentence
    assert read["answer"] in js
    blur_line = "I could not confidently identify any objects in this view."
    assert blurred["answer"].startswith(blur_line) and blur_line in js
    assert config.DISCLAIMER in js
