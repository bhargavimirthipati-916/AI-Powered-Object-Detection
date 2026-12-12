"""Build the landing page's images from the project's own test photo.

Every frame on the landing page is the real photo tests/assets/bus.jpg with a
colour grade applied here. Nothing is generated or invented.

Run:
    .\\.venv\\Scripts\\python.exe scripts\\build_landing_assets.py
Output: frontend/static/landing/img/*.webp
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "tests" / "assets" / "bus.jpg"
OUT = ROOT / "frontend" / "static" / "landing" / "img"

# Real detector / OCR boxes on bus.jpg (x1, y1, x2, y2), see BRIEF.md
BUS = (17, 224, 805, 736)
OCR = [(344, 546, 620, 584), (554, 571, 683, 621), (630, 427, 746, 461)]


def feathered_mask(shape, boxes, pad=24, feather=61):
    m = np.zeros(shape[:2], np.float32)
    for x1, y1, x2, y2 in boxes:
        m[max(0, y1 - pad):y2 + pad, max(0, x1 - pad):x2 + pad] = 1.0
    return cv2.GaussianBlur(m, (0, 0), feather / 3)[..., None]


def desaturate(img, amount):
    gray = cv2.cvtColor(img.astype(np.uint8), cv2.COLOR_BGR2GRAY)[..., None].astype(np.float32)
    return img * (1 - amount) + gray * amount


def save(name, img, quality=82):
    OUT.mkdir(parents=True, exist_ok=True)
    img = np.clip(img, 0, 255).astype(np.uint8)
    cv2.imwrite(str(OUT / f"{name}.webp"), img, [cv2.IMWRITE_WEBP_QUALITY, quality])
    # The far plane: a tiny, heavily blurred copy the page scales up behind the frame
    small = cv2.resize(img, (img.shape[1] // 5, img.shape[0] // 5), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), 6) * 0.55
    cv2.imwrite(str(OUT / f"{name}-amb.webp"), np.clip(small, 0, 255).astype(np.uint8),
                [cv2.IMWRITE_WEBP_QUALITY, 70])


def main() -> None:
    base = cv2.imread(str(SRC)).astype(np.float32)
    if base is None or base.size == 0:
        raise SystemExit(f"Cannot read {SRC}")

    # 1 Blur: roughly what a low-vision user, or a bad camera moment, starts with
    blur = cv2.GaussianBlur(base, (0, 0), 16)
    save("blur", desaturate(blur, 0.55) * 0.5 + 8)

    # 2 Objects: the photo as the camera sees it
    save("sharp", base * 0.88)

    # 3 Caution: everything except the bus falls away
    m = feathered_mask(base.shape, [BUS], pad=10, feather=90)
    save("caution", base * (0.16 + 0.84 * m) * 0.95)

    # 4 Text: quiet monochrome, the lettering lifted
    m = feathered_mask(base.shape, OCR, pad=18, feather=45)
    gray = desaturate(base, 1.0)
    save("text", gray * (0.42 + 0.5 * m))

    # 5 Telugu: the same street, warm evening grade
    warm = base.copy()
    warm[..., 0] *= 0.78  # blue
    warm[..., 1] *= 0.95  # green
    warm[..., 2] *= 1.06  # red
    save("telugu", warm * 0.8)

    # 6 Start: dimmed, so the call to action owns the frame
    save("start", base * 0.5)

    for p in sorted(OUT.glob("*.webp")):
        print(f"{p.name:22s} {p.stat().st_size // 1024:5d} KB")


if __name__ == "__main__":
    main()
