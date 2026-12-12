"""Flask API tests (using Flask's test client, no running server needed)."""

import io

from tests.conftest import ASSETS, jpeg_bytes


def post_image(client, url, data: bytes, name="capture.jpg", mimetype="image/jpeg", **fields):
    form = {"image": (io.BytesIO(data), name, mimetype), **fields}
    return client.post(url, data=form, content_type="multipart/form-data")


def test_index_page(client):
    r = client.get("/app")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    for label in ("Start Camera", "Stop Camera", "Switch Camera", "Capture Image", "Describe Scene",
                  "Read Text", "Start Voice Assistant", "Stop Voice Assistant", "High contrast",
                  "Speak results aloud", "Clear Results", "not a replacement"):
        assert label in html


def test_static_files(client):
    for path in ("/static/js/app.js", "/static/css/style.css", "/static/assets/logo.svg"):
        assert client.get(path).status_code == 200


def test_health(client):
    h = client.get("/api/health").get_json()
    assert h["ok"] and h["detector"]["available"] and h["ocr"]["available"]
    assert h["knowledge_base"]["passages"] > 0


def test_assist_describe(client):
    r = post_image(client, "/api/assist", (ASSETS / "bus.jpg").read_bytes(), task="describe")
    assert r.status_code == 200
    d = r.get_json()
    assert d["intent"] == "describe"
    assert {o["label"] for o in d["objects"]} >= {"bus", "person"}
    assert d["safety"]["checks"]


def test_assist_read(client, text_image):
    d = post_image(client, "/api/assist", jpeg_bytes(text_image), task="read").get_json()
    assert "platform" in d["text"]["full"].lower()


def test_assist_free_text_question(client):
    r = client.post("/api/assist", data={"query": "tips for reading text with glare"})
    d = r.get_json()
    assert r.status_code == 200 and d["intent"] == "ask" and d["guidance"]


def test_assist_requires_image_for_describe(client):
    r = client.post("/api/assist", data={"task": "describe"})
    assert r.status_code == 400
    assert "capture an image" in r.get_json()["answer"]


def test_assist_rejects_bad_task(client):
    r = client.post("/api/assist", data={"task": "hack"})
    assert r.status_code == 400 and not r.get_json()["ok"]


def test_assist_rejects_fake_image(client):
    r = post_image(client, "/api/assist", b"not really a jpeg" * 20, task="describe")
    assert r.status_code == 400
    assert "decoded" in r.get_json()["error"]


def test_assist_rejects_bad_type(client):
    r = post_image(client, "/api/assist", b"GIF89a....", name="x.gif", mimetype="image/gif", task="describe")
    assert r.status_code == 400


def test_upload_too_large(client):
    r = post_image(client, "/api/assist", b"0" * (9 * 1024 * 1024), task="describe")
    assert r.status_code == 413


def test_detect_and_ocr_endpoints(client, text_image):
    d = post_image(client, "/api/detect", (ASSETS / "zidane.jpg").read_bytes()).get_json()
    assert [x["label"] for x in d["detections"]].count("person") == 2
    o = post_image(client, "/api/ocr", jpeg_bytes(text_image)).get_json()
    assert o["ok"] and o["lines"]
    assert client.post("/api/detect").status_code == 400


def test_unknown_route_returns_json_404(client):
    r = client.get("/api/nope")
    assert r.status_code == 404 and r.get_json()["ok"] is False
