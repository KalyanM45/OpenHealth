"""Video and scan-stack detectors: prepare, train, evaluate.

    python -m openhealth_ml.vision prepare brain-tumor
    python -m openhealth_ml.vision train brain-tumor
    python -m openhealth_ml.vision evaluate brain-tumor

Patients are split once into train, validation and test. Validation sets the thresholds; test is scored once,
through the same ONNX runtime, decoder and tracker that the API uses.
"""

import gzip
import hashlib
import io
import json
import re
import shutil
import struct
import zipfile
from collections import defaultdict, deque
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Any, ClassVar

import cv2
import numpy as np
import yaml
from app.core.logging import get_logger
from app.monitoring.drift import profile
from app.vision.frames import FrameStack, describe
from app.vision.tracking import Detection, iou, track
from app.vision.yolo import YoloDetector
from PIL import Image

from openhealth_ml.cli import PipelineError, run
from openhealth_ml.detection import DATA, DetectorPipeline, boxes_from_mask, run_step
from openhealth_ml.ingest import fetch
from openhealth_ml.remote import fetch_members

logger = get_logger("ml.vision")

SOURCES = Path(__file__).parent / "sources"


@dataclass(frozen=True)
class Scan:
    ill: bool
    slices: Callable[[], Iterator[tuple[np.ndarray, np.ndarray]]]  # pictures with their outlines, in scan order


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

    def fetch(self, raw: Path) -> None:
        """The whole archive, or only the files listed in sources/<id>.json when `sha256` is empty."""
        if self.sha256:
            fetch(self.url, self.sha256, raw)
        else:
            fetch_members(self.url, json.loads((SOURCES / f"{self.disease_id}.json").read_text()), raw)

    def scans(self, archive: zipfile.ZipFile, seed: int) -> dict[str, Scan]:
        slices: dict[str, dict[int, dict[str, str]]] = defaultdict(lambda: defaultdict(dict))
        for name in archive.namelist():
            if m := re.match(self.pattern, name):
                slices[m["patient"]][int(m["slice"])]["mask" if m["mask"] else "image"] = name

        def read(files: dict[int, dict[str, str]]) -> Iterator[tuple[np.ndarray, np.ndarray]]:
            for _, found in sorted(files.items()):
                image = np.asarray(Image.open(io.BytesIO(archive.read(found["image"]))).convert("RGB"))[..., self.channel]
                # A slice without a mask file has nothing on it.
                mask = np.zeros_like(image)
                if "mask" in found:
                    mask = np.asarray(Image.open(io.BytesIO(archive.read(found["mask"]))).convert("L"))
                yield image, mask

        return {p: Scan(any("mask" in f for f in files.values()), partial(read, files)) for p, files in slices.items()}


def tumour_slices(outlines: list[np.ndarray], bright: int) -> list[bool]:
    """Whether the brightest value of each outline, in scan order, is the tumour.

    Where both show, the tumour is bright and the organ is grey. Where only one shows, it is bright, whichever it is.
    So slices with both settle their neighbours: a shape is what it lies over in the slice next to it.
    """
    organ: list[np.ndarray | None] = [None] * len(outlines)
    tumour: list[np.ndarray | None] = [None] * len(outlines)
    todo: deque[int] = deque()
    for i, o in enumerate(outlines):
        if (grey := (o > 0) & (o < bright)).any():
            organ[i], tumour[i] = grey, o == bright
            todo.append(i)
    while todo:
        i = todo.popleft()
        for j in (i - 1, i + 1):
            if not 0 <= j < len(outlines) or tumour[j] is not None or not (shape := outlines[j] == bright).any():
                continue
            on_tumour, on_organ = (shape & tumour[i]).sum(), (shape & organ[i]).sum()
            if on_tumour or on_organ:
                nothing = np.zeros_like(shape)
                tumour[j], organ[j] = (shape, nothing) if on_tumour > on_organ else (nothing, shape)
                todo.append(j)
    return [t is not None and bool(t.any()) for t in tumour]


@dataclass(frozen=True)
class SliceDataset(StackDataset):
    """Slices that all have an outline picture, in which each kind of tissue has its own number."""

    outline: tuple[str, str] = ("", "")  # what to replace in a slice's name to get the name of its outline
    label: int = 2  # the number of the tissue to find
    most: int = 100  # slices per person, spread evenly. Thin slices are nearly the same as their neighbours
    least: int = 80  # pixels. Specks smaller than this can be errors of the outline
    clear: frozenset[str] = frozenset()  # people known to have nothing. Others without an outline above `least` are left out
    slivers: bool = False  # whether the outlines have false thin lines
    lying: bool = False  # whether the slices lie on their side
    stretched: bool = False  # whether each outline was brightened on its own, so an organ alone looks like a tumour alone

    def scans(self, archive: zipfile.ZipFile, seed: int) -> dict[str, Scan]:
        slices: dict[str, dict[int, str]] = defaultdict(dict)
        names = set(archive.namelist())
        for name in names:
            # Challenges keep the outlines of their own test people to themselves. Those people are left out.
            if (m := re.match(self.pattern, name)) and name.replace(*self.outline) in names:
                slices[m["patient"]][int(m["slice"])] = name

        def picture(name: str) -> np.ndarray:
            values = np.asarray(Image.open(io.BytesIO(archive.read(name))).convert("L"))
            return values.T if self.lying else values

        organ_only: set[str] = set()

        def outline(name: str) -> np.ndarray:
            if name in organ_only:
                return np.zeros_like(picture(name))
            found = (picture(name.replace(*self.outline)) == self.label).astype(np.uint8) * 255
            # Outlines saved as JPG have false slivers, one or two pixels wide, where two tissues meet.
            return cv2.morphologyEx(found, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) if self.slivers else found

        def read(names: list[str], ill: bool) -> Iterator[tuple[np.ndarray, np.ndarray]]:
            for name in names:
                image = picture(name)
                yield image, outline(name) if ill else np.zeros_like(image)

        found = {}
        for patient, by_number in slices.items():
            names = [by_number[k] for k in sorted(by_number)]
            if self.stretched:
                tumour = tumour_slices([picture(n.replace(*self.outline))[::2, ::2] for n in names], self.label)
                organ_only |= {n for n, is_tumour in zip(names, tumour, strict=True) if not is_tumour}
            names = [names[i] for i in np.linspace(0, len(names) - 1, min(self.most, len(names))).round().astype(int)]
            ill = patient not in self.clear and any(boxes_from_mask(outline(n), self.least) for n in names)
            if ill or patient in self.clear:
                found[patient] = Scan(ill, partial(read, names, ill))
        logger.info("People", extra={"used": len(found), "too_small_to_tell": len(slices) - len(found)})
        return found


@dataclass(frozen=True)
class VolumeDataset(StackDataset):
    """Whole scans in one NIfTI file each. `pattern` matches the scan, `mask` is the name of its outline file."""

    mask: str = ""  # with {patient}
    window: tuple[float, float] | None = None  # the range shown from black to white. Without one, it follows each scan
    turn: bool = True  # whether the first axis runs from left to right, as the format asks, and not from top to bottom
    healthy: int = 0  # how many scans without an outline to use, picked at random

    def scans(self, archive: zipfile.ZipFile, seed: int) -> dict[str, Scan]:
        names = set(archive.namelist())
        found = {m["patient"]: n for n in sorted(names) if (m := re.match(self.pattern, n))}
        masks = {p: self.mask.format(patient=p) for p in found}
        ill = {p for p, m in masks.items() if m in names}
        clear = np.random.default_rng(seed).permutation(sorted(set(found) - ill))[: self.healthy].tolist()

        def read(patient: str) -> Iterator[tuple[np.ndarray, np.ndarray]]:
            volume = read_nifti(archive.read(found[patient])).astype(np.float32)
            outline = read_nifti(archive.read(masks[patient])) if patient in ill else np.zeros(volume.shape, np.uint8)
            if outline.shape != volume.shape:
                raise PipelineError(f"The outline of {patient} does not fit its scan")
            low, high = self.window or (0.0, float(np.percentile(volume[volume > 0], 99.7)))
            shown = (np.clip((volume - low) / (high - low), 0, 1) * 255).astype(np.uint8)
            for k in range(volume.shape[2]):
                pair = shown[:, :, k], (outline[:, :, k] > 0).astype(np.uint8) * 255
                yield tuple(np.rot90(p) for p in pair) if self.turn else pair

        return {p: Scan(p in ill, partial(read, p)) for p in [*sorted(ill), *clear]}


NIFTI_TYPES = {2: "u1", 4: "<i2", 8: "<i4", 16: "<f4", 64: "<f8", 256: "i1", 512: "<u2"}


def read_nifti(blob: bytes) -> np.ndarray:
    """The values of a NIfTI-1 file, scaled as its header says."""
    if blob[:2] == b"\x1f\x8b":
        blob = gzip.decompress(blob)
    shape = struct.unpack("<8h", blob[40:56])
    kind, start = struct.unpack("<h", blob[70:72])[0], int(struct.unpack("<f", blob[108:112])[0])
    slope, shift = struct.unpack("<2f", blob[112:120])
    size = shape[1 : 1 + shape[0]]
    values = np.frombuffer(blob, NIFTI_TYPES[kind], int(np.prod(size)), start).reshape(size, order="F")
    values = values.reshape(size[:3], order="F")
    return values * slope + shift if slope not in (0.0, 1.0) or shift else values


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
    ),
    "brain-bleed": StackDataset(
        "brain-bleed",
        "CT Images for Intracranial Hemorrhage (Hssayeni et al. 2020)",
        "https://www.kaggle.com/api/v1/datasets/download/vbookshelf/computed-tomography-ct-images",
        "c4054755fd7f67c3f16bf47eda87e2ef7d4a189363563ba5a606f1cc5430ea69",
        r"^.+/Patients_CT/(?P<patient>\d+)/brain/(?P<slice>\d+)(?P<mask>_HGE_Seg)?\.jpg$",
        1,
        "82 people with a head injury at one hospital in Hilla, Iraq, 36 of them with bleeding, head CT",
        (
            "82 people are few, and only about a dozen of those with bleeding are in the test. The results are a rough estimate.",
            "All of them had a head injury. Bleeding from other causes, such as a stroke, has not been tested.",
            "It needs the brain view of the CT. Other views, and scans with contrast, are untested.",
        ),
    ),
    "multiple-sclerosis": VolumeDataset(
        "multiple-sclerosis",
        "Brain MRI of Multiple Sclerosis with Lesion Segmentation (M Muslim et al. 2022)",
        "https://www.kaggle.com/api/v1/datasets/download/orvile/multiple-sclerosis-brain-mri-lesion-segmentation",
        "da8b9d10b0b653ec5c80b1ac5e123c5f0b26fadb6803df0b6bed9faa957fe040",
        r"^Patient-(?P<patient>\d+)/\d+-Flair\.nii$",
        0,
        "60 people with multiple sclerosis from 20 hospitals and clinics in Iraq, FLAIR brain MRI",
        (
            "Everyone in the data has multiple sclerosis. How often it marks a healthy brain has not been measured.",
            "Bright spots also come from age, migraine and high blood pressure. It cannot tell them apart.",
            "60 people are few, and only 12 of them are in the test. The results are a rough estimate.",
        ),
        mask="Patient-{patient}/{patient}-LesionSeg-Flair.nii",
        turn=False,
    ),
    "liver-tumour": SliceDataset(
        "liver-tumour",
        "LiTS, Liver Tumor Segmentation Benchmark (Bilic et al. 2017), as slices",
        "https://www.kaggle.com/api/v1/datasets/download/soumiksarkar46/liver-tumor-segmentation-slices",
        "a61c2a13aa931adc35746e2b85677bba8aae52d7c84166bbf132483cddaf5885",
        r"^train_images/train_images/volume-(?P<patient>\d+)_slice_(?P<slice>\d+)\.jpg$",
        0,
        "People from several hospitals, 13 of them without liver tumours, abdominal CT with contrast",
        (
            "Only 13 people without a tumour are in the data, so how often it marks a healthy liver is a rough estimate.",
            "People whose tumours are only a few pixels wide were left out. It will miss tumours that small.",
            "It does not tell a cancer from a harmless lump, and it marks tumours that started elsewhere in the same way.",
            "It needs a CT with contrast. Other scans are untested.",
        ),
        outline=("train_images/train_images", "train_masks/train_masks"),
        most=70,
        least=30,
        lying=True,
        slivers=True,
        # Those without tumours, as the makers of the benchmark list them.
        clear=frozenset("32 34 38 41 47 87 89 91 105 106 114 115 119".split()),
    ),
    "covid-ct": VolumeDataset(
        "covid-ct",
        "MosMedData, chest CT with COVID-19 related findings (Morozov et al. 2020)",
        "https://www.kaggle.com/api/v1/datasets/download/mathurinache/mosmeddata-chest-ct-scans-with-covid19",
        "",
        r"^.+/studies/CT-[01]/study_(?P<patient>\d+)\.nii$",
        0,
        "99 people examined in Moscow in spring 2020, 50 with changes from COVID-19 outlined and 49 with clear lungs, chest CT",
        (
            "The people with COVID-19 all had mild changes, on less than a quarter of the lungs. Severe cases are untested.",
            "Other lung infections look much the same. It cannot tell them apart.",
            "99 people are few. The results are a rough estimate.",
        ),
        mask="MosMedData Chest CT Scans with COVID-19 Related Findings COVID19_1110 1.0/masks/study_{patient}_mask.nii",
        window=(-1250.0, 250.0),
        healthy=49,
    ),
    "kidney-tumour": SliceDataset(
        "kidney-tumour",
        "KiTS19, Kidney Tumor Segmentation Challenge (Heller et al. 2019), as slices",
        "https://www.kaggle.com/api/v1/datasets/download/orvile/kits19-png-zipped",
        "b154c7798703c50f185841f31bf7b067084a5cb7dbfe44f0167b927e1a3396c1",
        r"^kits19_png/case_(?P<patient>\d+)/imaging/case_\d+_slice_(?P<slice>\d+)\.png$",
        0,
        "210 people who had a kidney tumour removed at one US hospital, abdominal CT with contrast",
        (
            "Everyone in the data has a tumour. How often it marks a healthy kidney has not been measured.",
            "It does not tell a cancer from a harmless lump. Simple cysts can look alike.",
            "It has seen CT with contrast, shown from air to bone. The usual soft-tissue view is untested.",
        ),
        outline=("/imaging/", "/segmentation/"),
        label=254,
        stretched=True,
        most=70,
    ),
}


def split_patients(patients: list[str], seed: int, params: dict, ill: set[str] | None = None) -> dict[str, list[str]]:
    """`ill` names those with a lesion, when not everyone has one. Every part then gets the same share of them."""
    if ill and len(ill) < len(patients):
        share = len(ill) / len(patients)
        some = {k: round(params[k] * share) for k in ("test_patients", "val_patients")}
        with_it = split_patients([p for p in patients if p in ill], seed, some)
        without = split_patients([p for p in patients if p not in ill], seed, {k: params[k] - n for k, n in some.items()})
        return {side: sorted(with_it[side] + without[side]) for side in with_it}
    order = np.random.default_rng(seed).permutation(sorted(patients)).tolist()
    n_test, n_val = params["test_patients"], params["val_patients"]
    return {"test": sorted(order[:n_test]), "val": sorted(order[n_test : n_test + n_val]), "train": sorted(order[n_test + n_val :])}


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
    healthy = [r["tracks"] for r in rows if not r["positive"]]
    return {
        "sensitivity": sum(r["true_positive"] for r in rows) / max(sum(r["positive"] for r in rows), 1),
        "specificity": sum(r["true_negative"] for r in rows) / max(sum(r["negative"] for r in rows), 1),
        "patients_found": float(np.mean([r["found"] for r in rows if r["positive"]] or [0.0])),
        "mean_iou": float(overlaps[overlaps > 0].mean()) if (overlaps > 0).any() else 0.0,
        "located": float((overlaps >= 0.5).mean()),
        "false_tracks_per_scan": float(np.mean([r["false_tracks"] for r in rows])),
        **({"healthy_left_clear": float(np.mean([not t for t in healthy]))} if healthy else {}),
    }


class ScanPipeline(DetectorPipeline):
    """Prepares the scans of one condition, trains the detector on them and tests it."""

    # Scans are grayscale and always upright: vary geometry and brightness, not colour.
    augment: ClassVar[dict[str, float]] = {
        "hsv_h": 0.0,
        "hsv_s": 0.0,
        "hsv_v": 0.35,
        "degrees": 10,
        "translate": 0.1,
        "scale": 0.3,
        "fliplr": 0.5,
        "mosaic": 0.5,
    }

    def __init__(self, disease_id: str, params: dict) -> None:
        params = params | {"vision": params["vision"] | params["vision_for"].get(disease_id, {})}
        super().__init__(disease_id, params, params["vision"], DATA / "stacks" / disease_id)
        self.source = STACKS[disease_id]
        if getattr(self.source, "lying", False):  # some of these are also upside down
            self.augment = self.augment | {"flipud": 0.5}

    def prepare(self) -> None:
        source = self.source
        raw = DATA / "raw" / f"{self.disease_id}.zip"
        source.fetch(raw)
        out = self.data_dir
        shutil.rmtree(out, ignore_errors=True)

        with zipfile.ZipFile(raw) as archive:
            scans = source.scans(archive, self.params["seed"])
            ill = {p for p, scan in scans.items() if scan.ill}
            splits = split_patients(list(scans), self.params["seed"], self.params["vision"], ill)
            truth: dict[str, Any] = {}
            for split, patients in splits.items():
                for patient in patients:
                    boxes = []
                    # Frames are renumbered from 0 in scan order.
                    for index, (image, mask) in enumerate(scans[patient].slices()):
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
        truth = json.loads((self.data_dir / "truth.json").read_text())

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
                "ci95": {
                    k: [round(float(q), 4) for q in np.percentile([d[k] for d in draws if k in d], [2.5, 97.5])] for k in summary
                },
                "patients": [{k: r[k] for k in ("patient", "found", "tracks", "false_tracks")} for r in rows],
            },
            "reference": {k: profile([s[k] for s in train_stats], bins=self.params["drift"]["bins"]) for k in train_stats[0]},
        }

    def write_samples(self, count: int = 3) -> None:
        """Held-out scans that ship with the model so anyone can try it. Chosen by file order, not by how well they score."""
        root = self.data_dir
        truth = json.loads((root / "truth.json").read_text())
        patients = [p for p, e in truth.items() if e["split"] == "test"][:count]
        (self.model_dir / "samples").mkdir(parents=True, exist_ok=True)
        for number, patient in enumerate(patients, start=1):
            with zipfile.ZipFile(self.model_dir / "samples" / f"scan-{number}.zip", "w", zipfile.ZIP_STORED) as archive:
                for path in sorted((root / "images" / "test").glob(f"{patient}__*.png")):
                    archive.write(path, path.name.split("__")[1])

    def _load(self, split: str) -> dict[str, tuple[FrameStack, list[list[tuple[float, ...]]]]]:
        root = self.data_dir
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


if __name__ == "__main__":
    run(partial(run_step, ScanPipeline, STACKS, __doc__))
