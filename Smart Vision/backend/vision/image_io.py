"""Image validation and decoding.

Every image that reaches an AI model passes through `load_image_from_bytes`, which:
  1. checks the file extension / MIME type,
  2. checks the size limit,
  3. actually decodes the bytes with OpenCV (so a renamed .exe cannot pass),
  4. checks the pixel dimensions and shrinks very large images to save CPU time.
"""

from __future__ import annotations

import cv2
import numpy as np

import config


class ImageValidationError(ValueError):
    """Raised when an uploaded image is missing, too large, or not a real image."""


MIN_SIDE = 32
MAX_SIDE = 1920  # larger images are scaled down (keeps aspect ratio)


def _extension(filename: str | None) -> str:
    if not filename or "." not in filename:
        return ""
    return filename.rsplit(".", 1)[1].lower()


def validate_upload_meta(filename: str | None, mimetype: str | None, size: int) -> None:
    """Cheap checks done before decoding."""
    if size <= 0:
        raise ImageValidationError("The image is empty.")
    if size > config.MAX_UPLOAD_BYTES:
        raise ImageValidationError(f"The image is larger than {config.MAX_UPLOAD_MB} MB.")
    ext = _extension(filename)
    if ext and ext not in config.ALLOWED_IMAGE_EXTENSIONS:
        raise ImageValidationError(f"File type .{ext} is not allowed. Use JPG, PNG or WEBP.")
    if mimetype and mimetype not in config.ALLOWED_IMAGE_MIMETYPES and mimetype != "application/octet-stream":
        raise ImageValidationError(f"MIME type {mimetype} is not allowed. Use JPG, PNG or WEBP.")


def load_image_from_bytes(data: bytes, filename: str | None = None, mimetype: str | None = None) -> np.ndarray:
    """Validate and decode image bytes into a BGR numpy array."""
    validate_upload_meta(filename, mimetype, len(data))
    buf = np.frombuffer(data, dtype=np.uint8)
    image = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    if image is None:
        raise ImageValidationError("The file could not be decoded as an image.")
    h, w = image.shape[:2]
    if min(h, w) < MIN_SIDE:
        raise ImageValidationError(f"The image is too small ({w}x{h}).")
    longest = max(h, w)
    if longest > MAX_SIDE:
        scale = MAX_SIDE / longest
        image = cv2.resize(image, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    return image


def load_image_from_path(path) -> np.ndarray:
    with open(path, "rb") as fh:
        return load_image_from_bytes(fh.read(), filename=str(path))
