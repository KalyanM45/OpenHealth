"""Notices pictures that are nothing like the ones a model learned from.

A classifier always answers, even about a plain red square. So a small general network, trained on everyday photos, turns every
picture into a list of numbers, and each model comes with a description of where its training pictures lie among them. A picture
far outside of that is refused instead of judged.
"""

from pathlib import Path
from typing import Any

import cv2
import numpy as np
import onnxruntime as ort

SIDE = 160
MOST_FRAMES = 12
DIRECTIONS = 24
#: Another check recognises a picture this many times better, so it was probably meant for that one.
CLEARER = 1.3


class Eye:
    """The general network. One is shared by all conditions."""

    def __init__(self, path: Path, threads: int = 2) -> None:
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        self.session = ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])

    def see(self, pictures: list[np.ndarray]) -> np.ndarray:
        """One row per picture. Pictures are uint8, gray or RGB."""
        rows = []
        for picture in pictures:
            small = cv2.resize(picture, (SIDE, SIDE), interpolation=cv2.INTER_AREA)
            if small.ndim == 2:
                small = np.repeat(small[..., None], 3, axis=2)
            row = self.session.run(None, {"picture": small.transpose(2, 0, 1)[None].astype(np.float32) / 255})[0][0]
            rows.append(row / (np.linalg.norm(row) + 1e-9))
        return np.stack(rows).astype(np.float32)


def learn(seen: np.ndarray) -> dict[str, np.ndarray]:
    """Where a set of pictures lies: its middle, its main directions, and how far it spreads along and beside them."""
    middle = seen.mean(axis=0)
    _, sizes, directions = np.linalg.svd(seen - middle, full_matrices=False)
    keep = min(DIRECTIONS, len(sizes) - 1)
    spread = sizes[:keep] / np.sqrt(len(seen))
    beside = np.sqrt((sizes[keep:] ** 2).sum() / len(seen))
    return {"middle": middle, "directions": directions[:keep], "spread": spread, "beside": np.array(beside)}


def away(seen: np.ndarray, known: dict[str, np.ndarray]) -> np.ndarray:
    """How far each picture lies from the set. Around 1 for a typical one."""
    offset = seen - known["middle"]
    along = offset @ known["directions"].T
    beside = np.sqrt(np.clip((offset**2).sum(axis=1) - (along**2).sum(axis=1), 0, None))
    return np.sqrt((((along / (known["spread"] + 1e-6)) ** 2).mean(axis=1) + (beside / known["beside"]) ** 2) / 2)


def glance(frames: list[np.ndarray], eye: Eye) -> np.ndarray:
    """What the network sees in some frames of an upload, spread evenly."""
    return eye.see([frames[i] for i in np.linspace(0, len(frames) - 1, min(MOST_FRAMES, len(frames))).round().astype(int)])


def unlike(seen: np.ndarray, known: dict[str, Any]) -> float:
    """How unusual an upload is. Up to 1 is accepted. For a scan, the most usual quarter counts: its ends may show little."""
    return float(np.quantile(away(seen, known), 0.25 if len(seen) > 1 else 0.5) / known["limit"])


def is_blank(frames: list[np.ndarray]) -> bool:
    return all(float(f.std(axis=(0, 1)).max()) < 2 for f in frames)
