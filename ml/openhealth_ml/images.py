"""Detectors learned from separate images: bowel polyps and breast lumps.

    python -m openhealth_ml.images prepare breast-lump
    python -m openhealth_ml.images train breast-lump
    python -m openhealth_ml.images evaluate breast-lump

These collections do not say which images belong to one person. Near-copies are found by comparing the pictures: all copies
go to the same side of the split, and copies whose labels disagree are left out.
"""

import hashlib
import io
import json
import re
import shutil
import zipfile
from abc import ABC, abstractmethod
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial
from pathlib import Path, PurePosixPath
from typing import Any, ClassVar

import numpy as np
import yaml
from app.core.logging import get_logger
from app.monitoring.drift import profile
from app.vision.frames import FrameStack, describe, load_frames
from app.vision.tracking import Detection, iou, track
from app.vision.yolo import YoloDetector
from PIL import Image
from scipy.stats import binomtest

from openhealth_ml.cli import run
from openhealth_ml.detection import DATA, DetectorPipeline, boxes_from_mask, run_step
from openhealth_ml.ingest import fetch
from openhealth_ml.remote import fetch_members

logger = get_logger("ml.images")

NORMAL = "normal"
MAX_VIDEO_FRAMES = 300  # as in the API
Box = tuple[float, float, float, float]


@dataclass(frozen=True)
class Picture:
    name: str
    label: str  # NORMAL or one of the collection's kinds
    image: Image.Image
    boxes: list[Box]


class Collection(ABC):
    """Where the images of one condition come from and how to read them."""

    title: ClassVar[str]
    url: ClassVar[str]
    kinds: ClassVar[tuple[str, ...]]
    population: ClassVar[str]
    caveats: ClassVar[tuple[str, ...]]
    color: ClassVar[bool] = False
    augment: ClassVar[dict[str, float]]
    copy_bits: ClassVar[int] = 30  # how different two pictures may be, of 256, to count as copies

    @abstractmethod
    def files(self) -> list[Path]:
        """Downloads what is missing and returns every raw file."""

    @abstractmethod
    def pictures(self) -> Iterator[Picture]: ...

    def videos(self) -> list[tuple[str, str, bytes]]:
        """(name, label, content) of footage to test on, if there is any."""
        return []


def _open(archive: zipfile.ZipFile, name: str, mode: str) -> Image.Image:
    return Image.open(io.BytesIO(archive.read(name))).convert(mode)


def _boxes(masks: list[np.ndarray]) -> list[Box]:
    return [b for m in masks for b in boxes_from_mask(m, max(20, m.size // 2000))]


class BowelImages(Collection):
    title = "Kvasir-SEG, Kvasir and HyperKvasir (Simula)"
    url = "https://datasets.simula.no/kvasir-seg/"
    kinds = ("polyp",)
    population = "1,000 bowel endoscopy frames with a polyp and 500 of a normal bowel, from hospitals in Norway"
    caveats = (
        "The normal frames all show one part of the bowel, the caecum. False alarms elsewhere may be more common.",
        "The data does not say which frames or videos come from the same person, so the results may be somewhat too good.",
        "Flat and very small polyps, which doctors also miss most often, are rare in the training data.",
    )
    color = True
    # An endoscope has no fixed way up, and colour shifts with its light.
    augment: ClassVar[dict[str, float]] = {
        "hsv_h": 0.01, "hsv_s": 0.4, "hsv_v": 0.35, "degrees": 45, "translate": 0.1, "scale": 0.4, "fliplr": 0.5, "flipud": 0.5,
        "mosaic": 0.5,
    }  # fmt: skip

    polyps = (
        "https://datasets.simula.no/downloads/kvasir-seg.zip",
        "03b30e21d584e04facf49397a2576738fd626815771afbbf788f74a7153478f7",
    )
    remote: ClassVar[dict[str, Any]] = json.loads((Path(__file__).parent / "sources" / "bowel.json").read_text())

    def files(self) -> list[Path]:
        raw = DATA / "raw"
        fetch(*self.polyps, raw / "polyp-kvasir.zip")
        for part, source in self.remote.items():
            fetch_members(source["url"], source["members"], raw / f"bowel-{part}.zip")
        return [raw / "polyp-kvasir.zip", raw / "bowel-frames.zip", raw / "bowel-videos.zip"]

    def pictures(self) -> Iterator[Picture]:
        polyps, normal, _ = self.files()
        with zipfile.ZipFile(polyps) as archive:
            for name in sorted(n for n in archive.namelist() if "/images/" in n and n.endswith(".jpg")):
                mask = np.asarray(_open(archive, name.replace("/images/", "/masks/"), "L"))
                yield Picture(PurePosixPath(name).stem, "polyp", _open(archive, name, "RGB"), _boxes([mask]))
        with zipfile.ZipFile(normal) as archive:
            for name in sorted(archive.namelist()):
                yield Picture(PurePosixPath(name).stem, NORMAL, _open(archive, name, "RGB"), [])

    def videos(self) -> list[tuple[str, str, bytes]]:
        with zipfile.ZipFile(self.files()[2]) as archive:
            return [(n, "polyp" if "/polyps/" in n else NORMAL, archive.read(n)) for n in sorted(archive.namelist())]


class BreastImages(Collection):
    title = "Breast Ultrasound Images, BUSI (Al-Dhabyani et al. 2020)"
    url = "https://www.kaggle.com/datasets/aryashah2k/breast-ultrasound-images-dataset"
    kinds = ("benign", "malignant")
    population = "ultrasound images from 600 women aged 25 to 75 at one hospital in Cairo"
    caveats = (
        "Reviewers of this data found copied images, some with contradictory labels, and some that do not show the breast. "
        "Copies that disagree were left out here; other errors remain.",
        "Many lumps in the data carry measuring marks drawn by the operator, which can give a lump away. "
        "Expect worse results on images without them.",
        "The data does not say which images come from the same person, so the results may be somewhat too good.",
    )
    augment: ClassVar[dict[str, float]] = {
        "hsv_h": 0.0, "hsv_s": 0.0, "hsv_v": 0.4, "degrees": 5, "translate": 0.1, "scale": 0.4, "fliplr": 0.5, "mosaic": 0.5,
    }  # fmt: skip

    archive = (
        "https://www.kaggle.com/api/v1/datasets/download/aryashah2k/breast-ultrasound-images-dataset",
        "7fffc86a517934da55021f66641d81383058d26a30adb0ffab3780ca7e52d57d",
    )

    def files(self) -> list[Path]:
        path = DATA / "raw" / "breast-busi.zip"
        fetch(*self.archive, path)
        return [path]

    def pictures(self) -> Iterator[Picture]:
        with zipfile.ZipFile(self.files()[0]) as archive:
            names = sorted(archive.namelist())
            for name in (n for n in names if n.endswith(").png")):
                label = PurePosixPath(name).parent.name
                masks = [np.asarray(_open(archive, m, "L")) for m in names if m.startswith(f"{name.removesuffix('.png')}_mask")]
                stem = re.sub(r"\W+", "-", PurePosixPath(name).stem).strip("-")
                yield Picture(stem, label, _open(archive, name, "RGB"), [] if label == NORMAL else _boxes(masks))


class Fractures(Collection):
    title = "FracAtlas (Abedeen et al. 2023)"
    url = "https://doi.org/10.1038/s41597-023-02432-4"
    kinds = ("fracture",)
    population = "X-rays of hands, legs, hips and shoulders from three hospitals in Bangladesh"
    caveats = (
        "The data does not say which X-rays come from the same person, so the results may be somewhat too good.",
        "Hairline breaks are often missed. If it hurts and looks wrong, a clear result here means nothing.",
        "It has not seen the skull, the spine or the ribs.",
    )
    copy_bits = 20  # X-rays share a black background. At 30, 316 different ones counted as copies and 221 breaks were dropped
    augment: ClassVar[dict[str, float]] = {
        "hsv_h": 0.0, "hsv_s": 0.0, "hsv_v": 0.4, "degrees": 15, "translate": 0.1, "scale": 0.4, "fliplr": 0.5, "flipud": 0.5,
        "mosaic": 0.5,
    }  # fmt: skip
    archive = (
        "https://www.kaggle.com/api/v1/datasets/download/mahmudulhasantasin/fracatlas-original-dataset",
        "b9841143f3ae8348b6540d1f036ebe2a098d309b9e21e8f3c3d3e70f24f8ef66",
    )
    CLEAR = 1400  # of 3,366 X-rays without a break. More of them only make training slower.

    def files(self) -> list[Path]:
        path = DATA / "raw" / "fracture.zip"
        fetch(*self.archive, path)
        return [path]

    def pictures(self) -> Iterator[Picture]:
        with zipfile.ZipFile(self.files()[0]) as archive:
            names = {PurePosixPath(n).stem: n for n in sorted(archive.namelist()) if n.endswith(".jpg")}
            broken = [s for s, n in names.items() if "/Fractured/" in n]
            clear = [s for s, n in names.items() if "/Non_fractured/" in n]
            clear = sorted(np.random.default_rng(0).permutation(clear)[: self.CLEAR].tolist())
            for stem in [*broken, *clear]:
                try:
                    image = _open(archive, names[stem], "RGB")
                except OSError:  # a few files are cut off
                    continue
                image.thumbnail((1024, 1024))
                rows = archive.read(f"FracAtlas/Annotations/YOLO/{stem}.txt").decode().splitlines() if stem in broken else []
                boxes = []
                for _, x, y, w, h in (map(float, r.split()) for r in rows if r.strip()):
                    boxes.append((max(0.0, x - w / 2), max(0.0, y - h / 2), min(1.0, x + w / 2), min(1.0, y + h / 2)))
                yield Picture(stem, "fracture" if stem in broken else NORMAL, image, boxes)


class JawXrays(Collection):
    title = "Dental OPG X-ray Dataset (Rahman et al. 2024)"
    url = "https://doi.org/10.17632/c4hhrkxytw.4"
    kinds = ("problem",)
    population = "232 panoramic X-rays of whole jaws from three dental clinics in Dhaka, Bangladesh"
    caveats = (
        "232 X-rays are very few. Its result on the 46 test X-rays is a rough estimate.",
        "It marks decay, infected roots, and broken or stuck teeth, but does not say which of them it is.",
        "Dentists look for early decay on small X-rays of a few teeth, which show more than a panoramic one.",
    )
    copy_bits = 4  # all jaws look alike, so only true copies count
    augment: ClassVar[dict[str, float]] = {
        "hsv_h": 0.0, "hsv_s": 0.0, "hsv_v": 0.4, "degrees": 5, "translate": 0.1, "scale": 0.4, "fliplr": 0.5, "mosaic": 0.7,
    }  # fmt: skip
    archive = (
        "https://www.kaggle.com/api/v1/datasets/download/imtkaggleteam/dental-opg-xray-dataset",
        "b01169c0a257c0f94909908d45cd0dc549dbf3bf92c77d62e4772bdc21d2911e",
    )
    HEALTHY = "5"  # the code of a tooth without a problem

    def files(self) -> list[Path]:
        path = DATA / "raw" / "dental.zip"
        fetch(*self.archive, path)
        return [path]

    def pictures(self) -> Iterator[Picture]:
        with zipfile.ZipFile(self.files()[0]) as archive:
            names = set(archive.namelist())
            for name in sorted(n for n in names if "/Original Dataset/" in n and n.endswith(".jpg")):
                if f"{name.removesuffix('.jpg')}.txt" not in names:
                    continue
                rows = [r.split() for r in archive.read(f"{name.removesuffix('.jpg')}.txt").decode().splitlines() if r.strip()]
                boxes = []
                for _, x, y, w, h in ([float(v) for v in r[:5]] for r in rows if r[0] != self.HEALTHY):
                    boxes.append((max(0.0, x - w / 2), max(0.0, y - h / 2), min(1.0, x + w / 2), min(1.0, y + h / 2)))
                yield Picture(f"jaw-{PurePosixPath(name).stem}", "problem" if boxes else NORMAL, _open(archive, name, "RGB"), boxes)


COLLECTIONS: dict[str, type[Collection]] = {
    "bowel-polyp": BowelImages,
    "breast-lump": BreastImages,
    "fracture": Fractures,
    "dental": JawXrays,
}


def near_copies(images: list[Image.Image], max_bits: int = 30) -> list[int]:
    """A group number per image. Images whose 256-bit difference hashes nearly match share one."""
    small = [np.asarray(i.convert("L").resize((17, 16), Image.Resampling.BILINEAR), int) for i in images]
    hashes = np.array([(a[:, 1:] > a[:, :-1]).ravel() for a in small])
    group = np.arange(len(images))
    for i in range(len(images)):
        for j in np.flatnonzero((hashes[i + 1 :] != hashes[i]).sum(axis=1) <= max_bits) + i + 1:
            group[group == group[j]] = group[i]
    return group.tolist()


def split_groups(labels: dict[int, str], seed: int, test: float = 0.2, val: float = 0.15) -> dict[int, str]:
    """Same share of every label on each side."""
    rng = np.random.default_rng(seed)
    side = {}
    for label in sorted(set(labels.values())):
        order = rng.permutation(sorted(g for g, found in labels.items() if found == label)).tolist()
        n_test, n_val = round(len(order) * test), round(len(order) * val)
        side |= {g: "test" if i < n_test else "val" if i < n_test + n_val else "train" for i, g in enumerate(order)}
    return side


def share(kinds: tuple[float, ...]) -> float:
    """How far a box leans to the last, most serious kind."""
    return kinds[-1] / max(sum(kinds), 1e-9)


def score_image(entry: dict[str, Any], found: list[Detection], start: float, serious_from: float | None) -> dict[str, Any]:
    boxes = [d for d in found if d.score >= start]
    best = [max((iou(tuple(t), d.box) for d in boxes), default=0.0) for t in entry["boxes"]]
    return {
        "label": entry["label"],
        "marked": bool(boxes),
        "hit": any(o >= 0.3 for o in best),
        "overlaps": [o for o in best if o > 0],
        "false": sum(all(iou(tuple(t), d.box) < 0.3 for t in entry["boxes"]) for d in boxes),
        "serious": serious_from is not None and any(share(d.kinds) >= serious_from for d in boxes),
    }


def summarise(rows: list[dict[str, Any]], kinds: tuple[str, ...]) -> dict[str, float]:
    def mean(values: list[float]) -> float:
        return float(np.mean(values)) if values else 0.0

    ill = [r for r in rows if r["label"] != NORMAL]
    result = {
        "sensitivity": mean([r["hit"] for r in ill]),
        "specificity": mean([not r["marked"] for r in rows if r["label"] == NORMAL]),
        "mean_iou": mean([o for r in ill for o in r["overlaps"]]),
        "false_boxes_per_image": mean([r["false"] for r in rows]),
    }
    if len(kinds) > 1:
        result |= {f"{kinds[-1]}_caught": mean([r["serious"] for r in ill if r["label"] == kinds[-1]])}
        result |= {f"{kinds[0]}_cleared": mean([not r["serious"] for r in ill if r["label"] == kinds[0]])}
    return result


def share_interval(hits: int, n: int) -> list[float]:
    """Wilson's 95% interval. Resampling would claim certainty when all of a few videos are found."""
    ci = binomtest(hits, n).proportion_ci(method="wilson")
    return [round(float(ci.low), 4), round(float(ci.high), 4)]


def false_alarms(videos: list[dict[str, Any]]) -> list[str]:
    """Says plainly how often footage without a finding was marked anyway."""
    clear = [v for v in videos if v["label"] == NORMAL]
    marked = [v for v in clear if v["tracks"]]
    if not marked:
        return []
    total = sum(v["tracks"] for v in marked)
    return [f"It marked {total} spots that were not there in {len(marked)} of {len(clear)} test videos of healthy people."]


class ImagePipeline(DetectorPipeline):
    """Prepares one collection, trains the detector on it and tests it on images, and on video where there is any."""

    def __init__(self, disease_id: str, params: dict) -> None:
        super().__init__(disease_id, params, params["images"][disease_id], DATA / "images" / disease_id)
        self.source = COLLECTIONS[disease_id]()
        self.augment = self.source.augment

    def prepare(self) -> None:
        shutil.rmtree(self.data_dir, ignore_errors=True)
        for kind in ("images", "labels"):
            for side in ("train", "val", "test"):
                (self.data_dir / kind / side).mkdir(parents=True)

        pictures = list(self.source.pictures())
        group = near_copies([p.image for p in pictures], self.source.copy_bits)
        seen: dict[int, set[str]] = defaultdict(set)
        for p, g in zip(pictures, group, strict=True):
            seen[g].add(p.label)
        side = split_groups({g: next(iter(found)) for g, found in seen.items() if len(found) == 1}, self.params["seed"])

        truth = {}
        for p, g in zip(pictures, group, strict=True):
            if g not in side or (p.label != NORMAL and not p.boxes):
                continue
            p.image.save(self.data_dir / "images" / side[g] / f"{p.name}.png")
            lines = [
                f"{self.source.kinds.index(p.label)} {(x1 + x2) / 2:.6f} {(y1 + y2) / 2:.6f} {x2 - x1:.6f} {y2 - y1:.6f}\n"
                for x1, y1, x2, y2 in p.boxes
            ]
            (self.data_dir / "labels" / side[g] / f"{p.name}.txt").write_text("".join(lines))
            truth[p.name] = {"split": side[g], "label": p.label, "group": g, "boxes": p.boxes}
        (self.data_dir / "truth.json").write_text(json.dumps(truth))
        (self.data_dir / "data.yaml").write_text(
            yaml.safe_dump(
                {
                    "path": str(self.data_dir.resolve()),
                    "train": "images/train",
                    "val": "images/val",
                    "names": dict(enumerate(self.source.kinds)),
                }
            )
        )
        for name in ("train", "val", "test"):
            labels = [e["label"] for e in truth.values() if e["split"] == name]
            logger.info("Split %s", name, extra={k: labels.count(k) for k in (NORMAL, *self.source.kinds)})
        logger.info("Left out", extra={"images": len(pictures) - len(truth), "groups": len(side)})

    def evaluate(self) -> dict[str, Any]:
        path = self.model_dir / "model.onnx"
        model = YoloDetector(path, threads=4)
        kinds = self.source.kinds
        truth = json.loads((self.data_dir / "truth.json").read_text())

        val, val_found = self._detect(model, truth, "val")

        def balance(start: float) -> float:
            s = summarise([score_image(e, d, start, None) for e, d in zip(val, val_found, strict=True)], kinds[:1])
            return s["sensitivity"] + s["specificity"] - 0.1 * s["false_boxes_per_image"]

        start = max((round(0.1 + 0.05 * i, 2) for i in range(13)), key=balance)
        serious_from = self._serious_cut(val, val_found, start) if len(kinds) > 1 else None

        test, test_found = self._detect(model, truth, "test")
        rows = [score_image(e, d, start, serious_from) for e, d in zip(test, test_found, strict=True)]
        summary = summarise(rows, kinds)
        rng = np.random.default_rng(self.params["seed"])
        draws = [summarise([rows[i] for i in rng.integers(len(rows), size=len(rows))], kinds) for _ in range(1000)]
        ci95 = {k: [round(float(q), 4) for q in np.percentile([d[k] for d in draws], [2.5, 97.5])] for k in summary}
        method = f"{len(test)} images held out of training and threshold setting"

        manifest: dict[str, Any] = {"threshold": start, "keep_threshold": round(start / 2, 3)}
        if serious_from is not None:
            manifest["serious_from"] = serious_from
        if footage := self.source.videos():
            manifest["min_track"], videos, video_ci, video_rows = self._evaluate_videos(model, footage, manifest)
            summary |= videos
            ci95 |= video_ci
            method += f", and {len(video_rows)} videos"
        else:
            video_rows = []

        stats = [describe(FrameStack([self._read(n, e)], 1)) for n, e in truth.items() if e["split"] == "train"]
        digest = hashlib.sha256()
        for raw in self.source.files():
            digest.update(raw.read_bytes())
        return {
            "disease_id": self.disease_id,
            "algorithm": Path(self.settings["base_model"]).stem,
            "model_file": "model.onnx",
            "model_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            **manifest,
            "trained_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "features": list(stats[0]),
            "data": {
                "title": self.source.title,
                "url": self.source.url,
                "sha256": digest.hexdigest(),
                "rows": len(truth),
                "people": len({e["group"] for e in truth.values()}),
                "population": self.source.population,
                "caveats": [*self.source.caveats, *false_alarms(video_rows)],
            },
            "evaluation": {
                "method": method,
                **{k: round(v, 4) for k, v in summary.items()},
                "ci95": ci95,
                "tested": {k: sum(r["label"] == k for r in rows) for k in (NORMAL, *kinds)},
                "videos": video_rows,
            },
            "reference": {k: profile([s[k] for s in stats], bins=self.params["drift"]["bins"]) for k in stats[0]},
        }

    def write_samples(self) -> None:
        """Held-out inputs in file order, not by how well they score."""
        out = self.model_dir / "samples"
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        truth = json.loads((self.data_dir / "truth.json").read_text())
        labels = (*self.source.kinds, NORMAL)
        for number, label in enumerate(labels, start=1):
            name = next(n for n, e in truth.items() if e["split"] == "test" and e["label"] == label)
            shutil.copy(self.data_dir / "images" / "test" / f"{name}.png", out / f"image-{number}.png")
        videos = self._split_videos(self.source.videos())[1]
        for number, label in enumerate(labels if videos else (), start=1):
            _, _, data = min((v for v in videos if v[1] == label), key=lambda v: len(v[2]))
            (out / f"video-{number}.avi").write_bytes(data)

    def _read(self, name: str, entry: dict[str, Any]) -> np.ndarray:
        path = self.data_dir / "images" / entry["split"] / f"{name}.png"
        return load_frames([(path.name, path.read_bytes())], 1, color=self.source.color).frames[0]

    def _detect(self, model: YoloDetector, truth: dict, split: str) -> tuple[list[dict], list[list[Detection]]]:
        entries = {n: e for n, e in truth.items() if e["split"] == split}
        return list(entries.values()), [model.detect(0, self._read(n, e), 0.05) for n, e in entries.items()]

    def _serious_cut(self, entries: list[dict], found: list[list[Detection]], start: float) -> float:
        """The highest cut that still calls 90% of the marked malignant lumps malignant."""
        shares = [
            max(share(d.kinds) for d in boxes if d.score >= start)
            for e, boxes in zip(entries, found, strict=True)
            if e["label"] == self.source.kinds[-1] and any(d.score >= start for d in boxes)
        ]
        return round(float(np.quantile(shares, 0.1, method="lower")), 3)

    @staticmethod
    def _split_videos(videos: list[tuple[str, str, bytes]]) -> tuple[list, list]:
        """One in three of each label sets the shortest track that counts; the rest are the test."""
        sides: tuple[list, list] = ([], [])
        for label in sorted({v[1] for v in videos}):
            for i, video in enumerate(v for v in videos if v[1] == label):
                sides[0 if i % 3 == 0 else 1].append(video)
        return sides

    def _evaluate_videos(self, model: YoloDetector, videos: list, thresholds: dict[str, Any]) -> tuple[int, dict, dict, list]:
        def detections(video: tuple[str, str, bytes]) -> list[list[Detection]]:
            stack = load_frames([(video[0], video[2])], MAX_VIDEO_FRAMES, color=self.source.color)
            return [model.detect(i, f, thresholds["keep_threshold"]) for i, f in enumerate(stack.frames)]

        def count(found: list[list[Detection]], length: int) -> int:
            return len(track(found, start_score=thresholds["threshold"], keep_score=thresholds["keep_threshold"], min_length=length))

        tune, test = self._split_videos(videos)
        tuned = [(label, detections((name, label, data))) for name, label, data in tune]

        def balance(length: int) -> float:
            ill = [count(d, length) > 0 for label, d in tuned if label != NORMAL]
            clear = [count(d, length) for label, d in tuned if label == NORMAL]
            return float(np.mean(ill)) - 0.1 * float(np.mean(clear))

        length = max((2, 3, 5, 8, 12), key=balance)
        logger.info("Thresholds set", extra={**thresholds, "min_track": length})

        rows = []
        for name, label, data in test:
            found = detections((name, label, data))
            rows.append({"video": PurePosixPath(name).stem, "label": label, "frames": len(found), "tracks": count(found, length)})
        hits = np.array([r["tracks"] > 0 for r in rows if r["label"] != NORMAL], float)
        interval = share_interval(int(hits.sum()), len(hits))
        return length, {"videos_found": float(hits.mean())}, {"videos_found": interval}, rows


if __name__ == "__main__":
    run(partial(run_step, ImagePipeline, COLLECTIONS, __doc__))
