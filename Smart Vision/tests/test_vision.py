"""Real-model tests: object detection, scene description and OCR on real images."""

import pytest

from backend.vision.detector import Detection, YoloxDetector, ModelUnavailableError, get_detector
from backend.vision.image_io import ImageValidationError, load_image_from_bytes
from backend.vision.ocr import OCRLine, get_ocr_engine, merge_lines
from backend.vision.scene import analyze_scene, position_of
from tests.conftest import jpeg_bytes


# ---------------------------------------------------------------- detection
def test_detector_finds_bus_and_people(bus_image):
    dets, ms = get_detector().detect(bus_image)
    labels = [d.label for d in dets]
    assert "bus" in labels
    assert labels.count("person") >= 3
    assert all(0.0 <= d.confidence <= 1.0 for d in dets)
    h, w = bus_image.shape[:2]
    for d in dets:
        x1, y1, x2, y2 = d.box
        assert 0 <= x1 < x2 < w and 0 <= y1 < y2 < h


def test_detector_finds_two_people(zidane_image):
    dets, _ = get_detector().detect(zidane_image)
    assert [d.label for d in dets].count("person") == 2


def test_detector_reports_nothing_on_blank_image(blank_image):
    dets, _ = get_detector().detect(blank_image)
    assert dets == []


def test_missing_model_raises_clear_error(tmp_path, blank_image):
    det = YoloxDetector(tmp_path / "missing.onnx")
    assert not det.available
    with pytest.raises(ModelUnavailableError):
        det.detect(blank_image)


# ---------------------------------------------------------------- image validation
def test_rejects_non_image_bytes():
    with pytest.raises(ImageValidationError):
        load_image_from_bytes(b"this is not an image" * 10, filename="fake.jpg")


def test_rejects_wrong_extension(bus_image):
    with pytest.raises(ImageValidationError):
        load_image_from_bytes(jpeg_bytes(bus_image), filename="photo.exe")


def test_rejects_empty_and_huge():
    with pytest.raises(ImageValidationError):
        load_image_from_bytes(b"", filename="a.jpg")
    with pytest.raises(ImageValidationError):
        load_image_from_bytes(b"0" * (9 * 1024 * 1024), filename="a.jpg")


# ---------------------------------------------------------------- scene description
def test_scene_from_real_detections(bus_image):
    dets, _ = get_detector().detect(bus_image)
    h, w = bus_image.shape[:2]
    scene = analyze_scene(dets, w, h)
    text = scene.description.lower()
    assert "bus" in text and "people" in text
    assert any(hz.label == "bus" and hz.level == "high" for hz in scene.hazards)
    # never an exact distance
    assert "metre" not in text and "meter" not in text and "feet" not in text


def test_scene_with_no_detections_is_honest():
    scene = analyze_scene([], 640, 480)
    assert scene.uncertain
    assert "could not confidently identify" in scene.description


def test_low_confidence_is_hedged():
    det = Detection("chair", 0.45, (10, 10, 100, 100))
    scene = analyze_scene([det], 640, 480)
    assert scene.description.startswith("Possibly")
    assert scene.uncertain


def test_positions():
    assert position_of((0, 0, 100, 10), 900) == "on the left"
    assert position_of((400, 0, 500, 10), 900) == "ahead"
    assert position_of((800, 0, 900, 10), 900) == "on the right"


def test_large_object_ahead_is_hazard():
    det = Detection("chair", 0.9, (100, 50, 540, 470))  # covers most of a 640x480 frame
    scene = analyze_scene([det], 640, 480)
    assert scene.hazards and "appears close in the camera view" in scene.hazards[0].message


# ---------------------------------------------------------------- OCR
def test_ocr_reads_rendered_text(text_image):
    lines, _, _ = get_ocr_engine().read(text_image)
    joined = " ".join(l.text for l in lines).lower()
    assert "platform" in joined
    assert "mind the step" in joined


def test_ocr_no_text(blank_image):
    lines, _, _ = get_ocr_engine().read(blank_image)
    assert lines == []


def test_merge_lines_joins_same_row():
    pieces = [OCRLine("2", 0.9, [500, 60, 540, 120]), OCRLine("Platform", 0.9, [30, 60, 480, 120]),
              OCRLine("Mind", 0.9, [30, 200, 200, 250])]
    merged = merge_lines(pieces)
    assert [m.text for m in merged] == ["Platform 2", "Mind"]
