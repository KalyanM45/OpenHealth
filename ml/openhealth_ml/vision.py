"""Video and scan-stack detectors: prepare, train, evaluate.

    python -m openhealth_ml.vision prepare brain-tumor
    python -m openhealth_ml.vision train brain-tumor
    python -m openhealth_ml.vision evaluate brain-tumor

Patients are split once into train, validation and test. Validation sets the thresholds; test is scored once,
through the same ONNX runtime, decoder and tracker that the API uses.
"""

import argparse
import hashlib
import io
import json
import re
import shutil
import zipfile
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import yaml
from app.core.logging import get_logger
from app.monitoring.drift import profile
from app.vision.frames import FrameStack, describe
from app.vision.tracking import Detection, iou, track
from app.vision.yolo import YoloDetector
from PIL import Image

from openhealth_ml.cli import run
from openhealth_ml.ingest import fetch
from openhealth_ml.tracking import RunTracker

logger = get_logger("ml.vision")

DATA = Path("data")


@dataclass(frozen=True)
class StackDataset:
    disease_id: str
    title: str
    url: str
    sha256: str
    pattern: str  # groups: patient, slice; mask files end in _mask
    channel: int
    population: str
    caveats: tuple[str, ...]


STACKS = {
    "brain-tumor": StackDataset(
        "brain-tumor",
        "LGG MRI Segmentation (TCGA, Buda et al. 2019)",
        "https://www.kaggle.com/api/v1/datasets/download/mateuszbuda/lgg-mri-segmentation",
        "cac105de01272f0ca28dc56178f8d164a7df85d118a5b4baca388d6bcb4e854e",
        r"^kaggle_3m/(?P<patient>TCGA_[^/]+)/[^/]+_(?P<slice>\d+)(?P<mask>_mask)?\.tif$",
        1,  # the FLAIR sequence, present for every patient
        "110 patients with lower-grade glioma from five US hospitals, FLAIR brain MRI",
        (
            "Every patient in the data has a tumour. How often it raises a false alarm on a healthy person has not been measured.",
            "It has only seen lower-grade glioma on FLAIR MRI. Other tumour types, other sequences and CT are untested.",
        ),
    )
}


def split_patients(patients: list[str], seed: int, params: dict) -> dict[str, list[str]]:
    order = np.random.default_rng(seed).permutation(sorted(patients)).tolist()
    n_test, n_val = params["test_patients"], params["val_patients"]
    return {"test": sorted(order[:n_test]), "val": sorted(order[n_test : n_test + n_val]), "train": sorted(order[n_test + n_val :])}


def boxes_from_mask(mask: np.ndarray, min_area: int) -> list[tuple[float, float, float, float]]:
    """One box per connected region, as x1, y1, x2, y2 fractions."""
    h, w = mask.shape
    # Close hairline gaps first so one lesion does not become several boxes.
    closed = cv2.morphologyEx((mask > 127).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    count, _, stats, _ = cv2.connectedComponentsWithStats(closed)
    return [(x / w, y / h, (x + bw) / w, (y + bh) / h) for x, y, bw, bh, area in stats[1:count].tolist() if area >= min_area]


def score(stacks: dict, detections: dict, start: float, keep: float) -> list[dict[str, Any]]:
    """Per-patient counts after tracking, so patients can be resampled for confidence intervals."""
    rows = []
    for patient, (_, truth) in stacks.items():
        tracks = track(detections[patient], start_score=start, keep_score=keep)
        predicted: dict[int, list[tuple[float, ...]]] = defaultdict(list)
        for t in tracks:
            for d in t.detections:
                predicted[d.frame].append(d.box)
        overlaps = [max((iou(box, p) for p in predicted[i]), default=0.0) for i, boxes in enumerate(truth) for box in boxes]
        hits = sum(any(iou(d.box, b) >= 0.3 for d in t.detections for b in truth[d.frame]) for t in tracks)
        rows.append(
            {
                "patient": patient,
                "positive": sum(bool(b) for b in truth),
                "negative": sum(not b for b in truth),
                "true_positive": sum(bool(b) and bool(predicted[i]) for i, b in enumerate(truth)),
                "true_negative": sum(not b and not predicted[i] for i, b in enumerate(truth)),
                "overlaps": overlaps,
                "tracks": len(tracks),
                "false_tracks": len(tracks) - hits,
                "found": hits > 0,
            }
        )
    return rows


def summarise(rows: list[dict[str, Any]]) -> dict[str, float]:
    overlaps = np.array([o for r in rows for o in r["overlaps"]])
    return {
        "sensitivity": sum(r["true_positive"] for r in rows) / max(sum(r["positive"] for r in rows), 1),
        "specificity": sum(r["true_negative"] for r in rows) / max(sum(r["negative"] for r in rows), 1),
        "patients_found": float(np.mean([r["found"] for r in rows])),
        "mean_iou": float(overlaps[overlaps > 0].mean()) if (overlaps > 0).any() else 0.0,
        "located": float((overlaps >= 0.5).mean()),
        "false_tracks_per_scan": float(np.mean([r["false_tracks"] for r in rows])),
    }


class ScanPipeline:
    """Prepares the scans of one condition, trains the detector on them and tests it."""

    def __init__(self, disease_id: str, params: dict) -> None:
        self.disease_id = disease_id
        self.params = params
        self.source = STACKS[disease_id]
        self.stacks_dir = DATA / "stacks" / disease_id
        self.model_dir = Path("models") / disease_id

    def prepare(self) -> None:
        source = self.source
        raw = DATA / "raw" / f"{self.disease_id}.zip"
        fetch(source.url, source.sha256, raw)
        out = self.stacks_dir
        shutil.rmtree(out, ignore_errors=True)

        slices: dict[str, dict[int, dict[str, str]]] = defaultdict(lambda: defaultdict(dict))
        with zipfile.ZipFile(raw) as archive:
            for name in archive.namelist():
                if m := re.match(source.pattern, name):
                    slices[m["patient"]][int(m["slice"])]["mask" if m["mask"] else "image"] = name
            splits = split_patients(list(slices), self.params["seed"], self.params["vision"])
            truth: dict[str, Any] = {}
            for split, patients in splits.items():
                for patient in patients:
                    boxes = []
                    # Frames are renumbered from 0 in scan order.
                    for index, (_, files) in enumerate(sorted(slices[patient].items())):
                        image = np.asarray(Image.open(io.BytesIO(archive.read(files["image"]))).convert("RGB"))[..., source.channel]
                        mask = np.asarray(Image.open(io.BytesIO(archive.read(files["mask"]))).convert("L"))
                        found = boxes_from_mask(mask, self.params["vision"]["min_lesion_pixels"])
                        boxes.append(found)
                        stem = f"{patient}__{index:03d}"
                        for kind in ("images", "labels"):
                            (out / kind / split).mkdir(parents=True, exist_ok=True)
                        Image.fromarray(image).convert("RGB").save(out / "images" / split / f"{stem}.png")
                        (out / "labels" / split / f"{stem}.txt").write_text(
                            "".join(
                                f"0 {(x1 + x2) / 2:.6f} {(y1 + y2) / 2:.6f} {x2 - x1:.6f} {y2 - y1:.6f}\n" for x1, y1, x2, y2 in found
                            )
                        )
                    truth[patient] = {"split": split, "boxes": boxes}
        (out / "truth.json").write_text(json.dumps(truth))
        (out / "data.yaml").write_text(
            yaml.safe_dump({"path": str(out.resolve()), "train": "images/train", "val": "images/val", "names": {0: "tumor"}})
        )
        for split, patients in splits.items():
            frames = [b for p in patients for b in truth[p]["boxes"]]
            logger.info(
                "Split %s",
                split,
                extra={"patients": len(patients), "slices": len(frames), "with_lesion": sum(bool(b) for b in frames)},
            )

    def train(self) -> None:
        from ultralytics import YOLO, settings

        settings.update({"sync": False, "mlflow": False})  # no usage reporting; we log to MLflow ourselves
        v = self.params["vision"]
        runs = (DATA / "runs").resolve()
        model = YOLO(v["base_model"])
        model.train(
            data=str(self.stacks_dir / "data.yaml"),
            epochs=v["epochs"], patience=v["patience"], imgsz=v["image_size"], batch=v["batch"], seed=self.params["seed"],
            workers=2, project=str(runs), name=self.disease_id, exist_ok=True, plots=False, verbose=False,
            # Scans are grayscale and always upright: vary geometry and brightness, not colour.
            hsv_h=0.0, hsv_s=0.0, hsv_v=0.35, degrees=10, translate=0.1, scale=0.3, fliplr=0.5, mosaic=0.5, close_mosaic=10,
        )  # fmt: skip
        # Ultralytics leaves caches among the labels, which would make DVC think that the data changed.
        for cache in (self.stacks_dir / "labels").glob("*.cache"):
            cache.unlink()

        best = YOLO(runs / self.disease_id / "weights" / "best.pt")
        exported = best.export(format="onnx", imgsz=v["image_size"], opset=17, simplify=True, device="cpu")
        out = self.model_dir
        out.mkdir(parents=True, exist_ok=True)
        shutil.copy(exported, out / "model.onnx")

    def evaluate(self) -> dict[str, Any]:
        source, v = self.source, self.params["vision"]
        path = self.model_dir / "model.onnx"
        model = YoloDetector(path, threads=4)

        val = self._load("val")
        val_detections = self._detect(model, val)
        grid = [(s, k) for s in (0.15, 0.2, 0.25, 0.3, 0.4, 0.5, 0.6) for k in (0.05, 0.1, 0.15, 0.2, 0.3) if k <= s]

        def balance(pair: tuple[float, float]) -> float:
            s = summarise(score(val, val_detections, *pair))
            return s["sensitivity"] + s["specificity"] - 0.1 * s["false_tracks_per_scan"]

        start, keep = max(grid, key=balance)

        logger.info("Thresholds set on validation patients", extra={"start": start, "keep": keep})

        test = self._load("test")
        rows = score(test, self._detect(model, test), start, keep)
        summary = summarise(rows)
        rng = np.random.default_rng(self.params["seed"])
        draws = [summarise([rows[i] for i in rng.integers(len(rows), size=len(rows))]) for _ in range(1000)]
        train_stats = [describe(s) for s, _ in self._load("train").values()]
        truth = json.loads((self.stacks_dir / "truth.json").read_text())

        blob = path.read_bytes()
        digest = hashlib.sha256(blob).hexdigest()
        return {
            "disease_id": self.disease_id,
            "algorithm": Path(v["base_model"]).stem,
            "model_file": "model.onnx",
            "model_sha256": digest,
            "threshold": start,
            "keep_threshold": keep,
            "trained_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "features": list(train_stats[0]),
            "data": {
                "title": source.title,
                "url": source.url,
                "sha256": hashlib.sha256((DATA / "raw" / f"{self.disease_id}.zip").read_bytes()).hexdigest(),
                "rows": sum(len(p["boxes"]) for p in truth.values()),
                "people": len(truth),
                "population": source.population,
                "caveats": list(source.caveats),
            },
            "evaluation": {
                "method": f"{len(test)} patients held out of training and threshold setting",
                **{k: round(s, 4) for k, s in summary.items()},
                "ci95": {k: [round(float(q), 4) for q in np.percentile([d[k] for d in draws], [2.5, 97.5])] for k in summary},
                "patients": [{k: r[k] for k in ("patient", "found", "tracks", "false_tracks")} for r in rows],
            },
            "reference": {k: profile([s[k] for s in train_stats], bins=self.params["drift"]["bins"]) for k in train_stats[0]},
        }

    def write_samples(self, count: int = 3) -> None:
        """Held-out scans that ship with the model so anyone can try it. Chosen by file order, not by how well they score."""
        root = self.stacks_dir
        truth = json.loads((root / "truth.json").read_text())
        patients = [p for p, e in truth.items() if e["split"] == "test"][:count]
        (self.model_dir / "samples").mkdir(parents=True, exist_ok=True)
        for number, patient in enumerate(patients, start=1):
            with zipfile.ZipFile(self.model_dir / "samples" / f"scan-{number}.zip", "w", zipfile.ZIP_STORED) as archive:
                for path in sorted((root / "images" / "test").glob(f"{patient}__*.png")):
                    archive.write(path, path.name.split("__")[1])

    def _load(self, split: str) -> dict[str, tuple[FrameStack, list[list[tuple[float, ...]]]]]:
        root = self.stacks_dir
        truth = json.loads((root / "truth.json").read_text())
        stacks = {}
        for patient, entry in truth.items():
            if entry["split"] == split:
                frames = [np.asarray(Image.open(p).convert("L")) for p in sorted((root / "images" / split).glob(f"{patient}__*.png"))]
                stacks[patient] = (FrameStack(frames, 1), entry["boxes"])
        return stacks

    @staticmethod
    def _detect(model: YoloDetector, stacks: dict) -> dict[str, list[list[Detection]]]:
        return {p: [model.detect(i, f, 0.02) for i, f in enumerate(s.frames)] for p, (s, _) in stacks.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=["prepare", "train", "evaluate"])
    parser.add_argument("disease", choices=STACKS)
    args = parser.parse_args()
    pipeline = ScanPipeline(args.disease, yaml.safe_load(Path("params.yaml").read_text()))
    if args.step == "prepare":
        pipeline.prepare()
    elif args.step == "train":
        pipeline.train()
    else:
        manifest = pipeline.evaluate()
        pipeline.write_samples()
        RunTracker(args.disease, pipeline.model_dir).record(manifest, dict(pipeline.params["vision"]))


if __name__ == "__main__":
    run(main)
