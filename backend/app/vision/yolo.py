"""Runs an exported YOLO detector with ONNX Runtime, so serving needs neither PyTorch nor Ultralytics."""

from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort

from app.vision.tracking import Detection


class YoloDetector:
    def __init__(self, path: Path, threads: int = 2) -> None:
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        self.session = ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])
        spec = self.session.get_inputs()[0]
        self.input_name = spec.name
        self.size = int(spec.shape[2])

    def _letterbox(self, image: np.ndarray) -> tuple[np.ndarray, float, int, int]:
        h, w = image.shape[:2]
        scale = self.size / max(h, w)
        nh, nw = round(h * scale), round(w * scale)
        top, left = (self.size - nh) // 2, (self.size - nw) // 2
        canvas = np.full((self.size, self.size, 3), 114, np.uint8)
        canvas[top : top + nh, left : left + nw] = cv2.resize(image, (nw, nh), interpolation=cv2.INTER_LINEAR)
        return canvas, scale, left, top

    def detect(self, frame: int, image: np.ndarray, min_score: float, nms_iou: float = 0.5) -> list[Detection]:
        """`image` is uint8 grayscale or RGB."""
        if image.ndim == 2:
            image = cv2.cvtColor(image, cv2.COLOR_GRAY2RGB)
        h, w = image.shape[:2]
        canvas, scale, left, top = self._letterbox(image)
        blob = canvas.transpose(2, 0, 1)[None].astype(np.float32) / 255
        raw = self.session.run(None, {self.input_name: blob})[0][0].T  # (anchors, 4 + classes)
        scores = raw[:, 4:].max(axis=1)
        keep = scores >= min_score
        raw, scores = raw[keep], scores[keep]
        if not len(raw):
            return []
        boxes = np.column_stack([raw[:, 0] - raw[:, 2] / 2, raw[:, 1] - raw[:, 3] / 2, raw[:, 2], raw[:, 3]])
        chosen = np.array(cv2.dnn.NMSBoxes(boxes.tolist(), scores.tolist(), min_score, nms_iou)).reshape(-1)
        found = []
        for i in chosen:
            x, y, bw, bh = boxes[i]
            corners = np.array(
                [(x - left) / scale / w, (y - top) / scale / h, (x + bw - left) / scale / w, (y + bh - top) / scale / h]
            )
            x1, y1, x2, y2 = np.clip(corners, 0, 1).tolist()
            if x2 > x1 and y2 > y1:
                found.append(Detection(frame, (x1, y1, x2, y2), float(scores[i]), tuple(raw[i, 4:].tolist())))
        return found
