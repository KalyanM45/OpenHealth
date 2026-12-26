"""Runs an exported picture classifier with ONNX Runtime.

The network gives one map per kind, and the score of a kind is the average of its map. The map therefore shows exactly which parts
of the picture made up the score.
"""

from pathlib import Path
from typing import Any

import cv2
import numpy as np
import onnxruntime as ort


def fit_square(image: np.ndarray, size: int) -> np.ndarray:
    """The whole picture on a square. Training and serving both use this."""
    return cv2.resize(image, (size, size), interpolation=cv2.INTER_AREA)


def probabilities(scores: np.ndarray, calibration: dict[str, Any]) -> np.ndarray:
    """Softmax after the correction learned on held-out people. `scores` is (pictures, kinds)."""
    z = scores * calibration["scale"] + np.asarray(calibration["shift"])
    z = np.exp(z - z.max(axis=1, keepdims=True))
    return z / z.sum(axis=1, keepdims=True)


class PhotoSorter:
    def __init__(self, path: Path, threads: int = 2) -> None:
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        self.session = ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])
        spec = self.session.get_inputs()[0]
        self.input_name = spec.name
        self.size = int(spec.shape[2])

    def maps(self, image: np.ndarray) -> np.ndarray:
        """`image` is uint8 grayscale or RGB. Returns (kinds, rows, columns)."""
        square = fit_square(image, self.size)
        if square.ndim == 2:
            square = np.repeat(square[..., None], 3, axis=2)
        blob = square.transpose(2, 0, 1)[None].astype(np.float32) / 255
        return self.session.run(None, {self.input_name: blob})[0][0]
