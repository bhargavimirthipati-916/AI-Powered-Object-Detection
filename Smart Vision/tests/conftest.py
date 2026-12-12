"""Shared pytest fixtures. Run all tests with:
    .\\.venv\\Scripts\\python.exe -m pytest -v
"""

import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

ASSETS = Path(__file__).resolve().parent / "assets"


@pytest.fixture(scope="session")
def bus_image():
    from backend.vision.image_io import load_image_from_path
    return load_image_from_path(ASSETS / "bus.jpg")


@pytest.fixture(scope="session")
def zidane_image():
    from backend.vision.image_io import load_image_from_path
    return load_image_from_path(ASSETS / "zidane.jpg")


@pytest.fixture(scope="session")
def text_image():
    """A real rendered image of printed text (white background, black letters)."""
    img = np.full((300, 900, 3), 255, np.uint8)
    cv2.putText(img, "EXIT - Platform 2", (30, 110), cv2.FONT_HERSHEY_SIMPLEX, 2.0, (0, 0, 0), 4)
    cv2.putText(img, "Mind the step", (30, 230), cv2.FONT_HERSHEY_DUPLEX, 1.6, (20, 20, 120), 3)
    return img


@pytest.fixture(scope="session")
def blank_image():
    return np.full((480, 640, 3), 128, np.uint8)


def jpeg_bytes(img) -> bytes:
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return buf.tobytes()


@pytest.fixture(scope="session")
def client():
    from app import create_app
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()
