"""Object detection with a pretrained YOLOX-S model (COCO, 80 classes) on the CPU.

Model: `models/yolox_s.onnx` from the official OpenCV Model Zoo
(huggingface.co/opencv/object_detection_yolox, Apache-2.0, ~36 MB).
Run with ONNX Runtime; no PyTorch needed.

Every detection returned here comes from real model inference. Nothing is invented.
"""

from __future__ import annotations

import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import cv2
import numpy as np

import config

COCO_CLASSES = (
    "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train", "truck", "boat",
    "traffic light", "fire hydrant", "stop sign", "parking meter", "bench", "bird", "cat",
    "dog", "horse", "sheep", "cow", "elephant", "bear", "zebra", "giraffe", "backpack",
    "umbrella", "handbag", "tie", "suitcase", "frisbee", "skis", "snowboard", "sports ball",
    "kite", "baseball bat", "baseball glove", "skateboard", "surfboard", "tennis racket",
    "bottle", "wine glass", "cup", "fork", "knife", "spoon", "bowl", "banana", "apple",
    "sandwich", "orange", "broccoli", "carrot", "hot dog", "pizza", "donut", "cake", "chair",
    "couch", "potted plant", "bed", "dining table", "toilet", "tv", "laptop", "mouse",
    "remote", "keyboard", "cell phone", "microwave", "oven", "toaster", "sink",
    "refrigerator", "book", "clock", "vase", "scissors", "teddy bear", "hair drier",
    "toothbrush",
)

MODEL_PATH = config.MODELS_DIR / "yolox_s.onnx"
INPUT_SIZE = 640
NMS_THRESHOLD = 0.45


@dataclass
class Detection:
    label: str
    confidence: float
    box: tuple[int, int, int, int]  # x1, y1, x2, y2 in original image pixels

    def to_dict(self) -> dict:
        d = asdict(self)
        d["confidence"] = round(self.confidence, 3)
        d["box"] = list(self.box)
        return d


class ModelUnavailableError(RuntimeError):
    """Raised when the model file is missing or fails to load."""


class YoloxDetector:
    def __init__(self, model_path: Path = MODEL_PATH):
        self.model_path = Path(model_path)
        self._session = None
        self._lock = threading.Lock()
        self._grids, self._strides = self._make_grids(INPUT_SIZE)

    # -- loading -----------------------------------------------------------
    @property
    def available(self) -> bool:
        return self.model_path.is_file()

    def _load(self):
        if self._session is not None:
            return self._session
        if not self.available:
            raise ModelUnavailableError(f"Detection model not found at {self.model_path}")
        import onnxruntime as ort

        try:
            self._session = ort.InferenceSession(str(self.model_path), providers=["CPUExecutionProvider"])
        except Exception as exc:  # corrupt file, wrong format, etc.
            raise ModelUnavailableError(f"Detection model failed to load: {exc}") from exc
        self._input_name = self._session.get_inputs()[0].name
        return self._session

    @staticmethod
    def _make_grids(size: int):
        grids, strides = [], []
        for stride in (8, 16, 32):
            n = size // stride
            xv, yv = np.meshgrid(np.arange(n), np.arange(n))
            grid = np.stack((xv, yv), 2).reshape(-1, 2)
            grids.append(grid)
            strides.append(np.full((grid.shape[0], 1), stride))
        return np.concatenate(grids).astype(np.float32), np.concatenate(strides).astype(np.float32)

    # -- inference ---------------------------------------------------------
    @staticmethod
    def _letterbox(image: np.ndarray):
        h, w = image.shape[:2]
        ratio = min(INPUT_SIZE / h, INPUT_SIZE / w)
        resized = cv2.resize(image, (int(w * ratio), int(h * ratio)), interpolation=cv2.INTER_LINEAR)
        padded = np.full((INPUT_SIZE, INPUT_SIZE, 3), 114.0, dtype=np.float32)
        padded[: resized.shape[0], : resized.shape[1]] = resized
        return padded, ratio

    def detect(self, image_bgr: np.ndarray, min_confidence: float | None = None) -> tuple[list[Detection], float]:
        """Run the model. Returns (detections sorted by confidence, inference milliseconds)."""
        min_conf = config.DETECTION_MIN_CONFIDENCE if min_confidence is None else min_confidence
        session = self._load()
        padded, ratio = self._letterbox(image_bgr)
        blob = padded.transpose(2, 0, 1)[np.newaxis]  # NCHW, BGR, 0-255 (as the model expects)

        start = time.perf_counter()
        with self._lock:
            out = session.run(None, {self._input_name: blob})[0][0]
        elapsed_ms = (time.perf_counter() - start) * 1000

        # Decode YOLOX outputs: (cx, cy, w, h, objectness, 80 class scores)
        xy = (out[:, :2] + self._grids) * self._strides
        wh = np.exp(out[:, 2:4]) * self._strides
        scores = out[:, 4:5] * out[:, 5:]
        class_ids = scores.argmax(1)
        class_scores = scores[np.arange(len(scores)), class_ids]
        keep = class_scores >= min_conf
        if not keep.any():
            return [], elapsed_ms

        xy, wh, class_ids, class_scores = xy[keep], wh[keep], class_ids[keep], class_scores[keep]
        boxes_xywh = np.concatenate([xy - wh / 2, wh], axis=1) / ratio
        idx = cv2.dnn.NMSBoxesBatched(
            boxes_xywh.tolist(), class_scores.tolist(), class_ids.tolist(), min_conf, NMS_THRESHOLD
        )
        h, w = image_bgr.shape[:2]
        detections = []
        for i in np.array(idx).flatten():
            x, y, bw, bh = boxes_xywh[i]
            x1, y1 = max(0, int(x)), max(0, int(y))
            x2, y2 = min(w - 1, int(x + bw)), min(h - 1, int(y + bh))
            if x2 <= x1 or y2 <= y1:
                continue
            detections.append(Detection(COCO_CLASSES[int(class_ids[i])], float(class_scores[i]), (x1, y1, x2, y2)))
        detections.sort(key=lambda d: d.confidence, reverse=True)
        return detections, elapsed_ms


_detector: YoloxDetector | None = None


def get_detector() -> YoloxDetector:
    """Shared detector instance (model loads once, on first use)."""
    global _detector
    if _detector is None:
        _detector = YoloxDetector()
    return _detector
