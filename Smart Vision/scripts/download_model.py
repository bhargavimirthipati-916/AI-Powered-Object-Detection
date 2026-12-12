"""Download the object detection model (YOLOX-S, ~36 MB) into models/ and verify it.

Source: official OpenCV Model Zoo on Hugging Face (Apache-2.0 licence).
Run:
    .\\.venv\\Scripts\\python.exe scripts\\download_model.py
"""

import hashlib
import sys
import urllib.request
from pathlib import Path

URL = "https://huggingface.co/opencv/object_detection_yolox/resolve/main/object_detection_yolox_2022nov.onnx"
SHA256 = "c5c2d13e59ae883e6af3b45daea64af4833a4951c92d116ec270d9ddbe998063"
TARGET = Path(__file__).resolve().parent.parent / "models" / "yolox_s.onnx"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    if TARGET.exists() and sha256(TARGET) == SHA256:
        print(f"Model already present and verified: {TARGET}")
        return 0
    TARGET.parent.mkdir(exist_ok=True)
    tmp = TARGET.with_suffix(".part")
    print(f"Downloading {URL}\n  -> {TARGET} (~36 MB)")
    urllib.request.urlretrieve(URL, tmp)
    digest = sha256(tmp)
    if digest != SHA256:
        tmp.unlink()
        print(f"Checksum mismatch ({digest}). File deleted. Try again.")
        return 1
    tmp.replace(TARGET)
    print("Download complete and checksum verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
