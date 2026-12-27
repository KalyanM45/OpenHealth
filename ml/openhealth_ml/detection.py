"""What every model that marks an area has in common: a YOLO detector trained on boxes and served as ONNX."""

import argparse
import shutil
from abc import ABC, abstractmethod
from collections.abc import Iterable
from pathlib import Path
from typing import Any, ClassVar

import cv2
import numpy as np
import yaml

from openhealth_ml.tracking import RunTracker

DATA = Path("data")


def boxes_from_mask(mask: np.ndarray, min_area: int) -> list[tuple[float, float, float, float]]:
    """One box per connected region, as x1, y1, x2, y2 fractions."""
    h, w = mask.shape
    # Close hairline gaps first so one lesion does not become several boxes.
    closed = cv2.morphologyEx((mask > 127).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    count, _, stats, _ = cv2.connectedComponentsWithStats(closed)
    return [(x / w, y / h, (x + bw) / w, (y + bh) / h) for x, y, bw, bh, area in stats[1:count].tolist() if area >= min_area]


class DetectorPipeline(ABC):
    """Prepare, train, evaluate. Subclasses decide how the data is laid out and what counts as a good result."""

    #: How training images are varied, in Ultralytics' names.
    augment: ClassVar[dict[str, float]] = {}

    def __init__(self, disease_id: str, params: dict, settings: dict, data_dir: Path) -> None:
        self.disease_id = disease_id
        self.params = params
        self.settings = settings
        self.data_dir = data_dir
        self.model_dir = Path("models") / disease_id

    @abstractmethod
    def prepare(self) -> None:
        """Write images, labels and ``data.yaml`` for training, and ``truth.json`` for testing."""

    @abstractmethod
    def evaluate(self) -> dict[str, Any]:
        """Set the thresholds on validation data, score the test data once and return the manifest."""

    @abstractmethod
    def write_samples(self) -> None:
        """Held-out inputs that ship with the model so anyone can try it."""

    def unfinished(self, last: Path) -> bool:
        """Whether a training with the same data and settings was interrupted, so it can go on from its last round."""
        if not last.exists() or last.stat().st_mtime < (self.data_dir / "data.yaml").stat().st_mtime:
            return False
        import torch

        saved = torch.load(last, map_location="cpu", weights_only=False)  # our own file; a finished one says round -1
        used, v = saved["train_args"], self.settings
        same = all(used[a] == v[b] for a, b in (("imgsz", "image_size"), ("batch", "batch"), ("epochs", "epochs")))
        return saved["epoch"] >= 0 and same

    def train(self) -> None:
        from ultralytics import YOLO, settings

        settings.update({"sync": False, "mlflow": False})  # no usage reporting; we log to MLflow ourselves
        v = self.settings
        runs = (DATA / "runs").resolve()
        last = runs / self.disease_id / "weights" / "last.pt"
        if self.unfinished(last):
            YOLO(last).train(resume=True, workers=0)
        else:
            YOLO(v["base_model"]).train(
                data=str(self.data_dir / "data.yaml"),
                epochs=v["epochs"], patience=v["patience"], imgsz=v["image_size"], batch=v["batch"], seed=self.params["seed"],
                # Pictures are loaded in this process. On Windows every loading helper is a full copy of it, and there were six.
                workers=0, project=str(runs), name=self.disease_id, exist_ok=True, plots=False, verbose=False,
                close_mosaic=10, **self.augment,
            )  # fmt: skip
        # Ultralytics leaves caches among the labels, which would make DVC think that the data changed.
        for cache in (self.data_dir / "labels").glob("*.cache"):
            cache.unlink()

        best = YOLO(runs / self.disease_id / "weights" / "best.pt")
        exported = best.export(format="onnx", imgsz=v["image_size"], opset=17, simplify=True, device="cpu")
        self.model_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy(exported, self.model_dir / "model.onnx")

    def package(self) -> None:
        manifest = self.evaluate()
        self.write_samples()
        RunTracker(self.disease_id, self.model_dir).record(manifest, dict(self.settings))


def run_step(pipeline: type[DetectorPipeline], diseases: Iterable[str], description: str | None) -> None:
    parser = argparse.ArgumentParser(description=description, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=["prepare", "train", "evaluate"])
    parser.add_argument("disease", choices=diseases)
    args = parser.parse_args()
    chosen = pipeline(args.disease, yaml.safe_load(Path("params.yaml").read_text()))
    {"prepare": chosen.prepare, "train": chosen.train, "evaluate": chosen.package}[args.step]()
