"""Detectors: one per input type. Each validates an input, runs the current model and explains the result."""

import asyncio
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from app.core.exceptions import InferenceError, InvalidInputError, OpenHealthError
from app.core.logging import get_logger
from app.domain.schemas import (
    ClassLabel,
    Contribution,
    DiseaseSpec,
    FindingTrack,
    FrameBox,
    FrameSet,
    KindShare,
    Prediction,
    Trace,
    TraceMark,
)
from app.models.registry import LoadedModel, ModelRegistry
from app.signals.readers import READERS
from app.signals.recording import SHOWN_RATE, Recording
from app.vision.familiar import CLEARER, glance, is_blank, unlike
from app.vision.frames import FrameStack, describe
from app.vision.sorter import probabilities
from app.vision.tracking import Track, track

logger = get_logger("detectors")


@dataclass(frozen=True)
class Outcome:
    prediction: Prediction
    features: dict[str, float] = field(default_factory=dict)  # numbers that drift monitoring compares


class Detector(ABC):
    def __init__(self, spec: DiseaseSpec, models: ModelRegistry) -> None:
        self.spec = spec
        self.models = models
        self._normal = next(c for c in spec.classes if c.is_normal)
        self._findings = [c for c in spec.classes if not c.is_normal]

    @abstractmethod
    def validate(self, payload: Any) -> None:
        """Raise ``InvalidInputError`` when the payload cannot be analysed."""

    @abstractmethod
    def summarize_input(self, payload: Any) -> dict[str, Any]: ...

    @abstractmethod
    def _run(self, payload: Any, loaded: LoadedModel) -> dict[str, Any]:
        """Return the model-specific ``Prediction`` fields, including ``score``, and ``features``.

        ``label`` is the class found, or None when nothing was.
        """

    def _recognise(self, payload: Any, loaded: LoadedModel) -> None:  # noqa: B027 - most inputs need no such check
        """Raise ``InvalidInputError`` when the input is nothing like what the model learned from."""

    def _predict(self, payload: Any) -> Outcome:
        loaded = self.models.get(self.spec.id)
        started = time.perf_counter()
        try:
            self._recognise(payload, loaded)
            fields = self._run(payload, loaded)
        except OpenHealthError:
            raise
        except Exception as exc:
            raise InferenceError("The model could not analyse this input", details={"reason": str(exc)}) from exc
        elapsed = (time.perf_counter() - started) * 1000
        features = fields.pop("features")
        prediction = Prediction(
            label=fields.pop("label") or self._normal,
            threshold=loaded.manifest["threshold"],
            model_version=loaded.version,
            inference_ms=round(elapsed, 1),
            **fields,
        )
        logger.info(
            "Prediction complete",
            extra={
                "disease": self.spec.id,
                "version": loaded.version,
                "label": prediction.label.key,
                "inference_ms": prediction.inference_ms,
            },
        )
        return Outcome(prediction, features)

    async def predict(self, payload: Any) -> Outcome:
        return await asyncio.to_thread(self._predict, payload)


class TabularDetector(Detector):
    def validate(self, payload: dict[str, float]) -> None:
        if not isinstance(payload, dict):
            raise InvalidInputError(f"'{self.spec.id}' expects clinical values")
        errors: list[dict[str, str]] = []
        for f in self.spec.features:
            value = payload.get(f.name)
            if value is None:
                errors.append({"field": f.name, "message": "is required"})
            elif not np.isfinite(value):
                errors.append({"field": f.name, "message": "must be a finite number"})
            elif f.min is not None and value < f.min:
                errors.append({"field": f.name, "message": f"must be >= {f.min:g}"})
            elif f.max is not None and value > f.max:
                errors.append({"field": f.name, "message": f"must be <= {f.max:g}"})
            elif f.options and value not in {o.value for o in f.options}:
                errors.append({"field": f.name, "message": "is not one of the allowed options"})
        unknown = set(payload) - {f.name for f in self.spec.features}
        errors.extend({"field": name, "message": "is not a recognised feature"} for name in sorted(unknown))
        if errors:
            raise InvalidInputError("Some clinical values are invalid", details={"errors": errors})

    def summarize_input(self, payload: dict[str, float]) -> dict[str, Any]:
        labels = [f.label for f in self.spec.features]
        values = {}
        for f in self.spec.features:
            # Breast features reuse labels such as "Texture" across groups.
            label = f"{f.label} ({f.group.lower()})" if labels.count(f.label) > 1 else f.label
            option = next((o.label for o in f.options or [] if o.value == payload[f.name]), None)
            values[label] = option or f"{payload[f.name]:g}{f' {f.unit}' if f.unit else ''}"
        return {"type": "tabular", "values": values}

    def _run(self, payload: dict[str, float], loaded: LoadedModel) -> dict[str, Any]:
        names = loaded.manifest["features"]
        reference = loaded.manifest["reference"]
        base = [float(payload[n]) for n in names]
        # Row 0 is the person. Row i has value i swapped for that of a typical healthy person: the change is its effect.
        rows = [base] + [[reference[n]["typical"] if j == i else v for j, v in enumerate(base)] for i, n in enumerate(names)]
        p = loaded.model.predict_proba(pd.DataFrame(rows, columns=names))[:, 1]
        labels = {f.name: f.label for f in self.spec.features}
        contributions = [
            Contribution(
                name=n, label=labels[n], value=base[i], typical=reference[n]["typical"], effect=round(float(p[0] - p[i + 1]), 4)
            )
            for i, n in enumerate(names)
        ]
        contributions.sort(key=lambda c: abs(c.effect), reverse=True)
        return {
            "score": float(p[0]),
            "label": self._findings[0] if bool(p[0] >= loaded.manifest["threshold"]) else None,
            "contributions": contributions,
            "features": dict(zip(names, base, strict=True)),
        }


class StackDetector(Detector):
    """Finds a lesion on every frame and links the boxes into tracks."""

    def validate(self, payload: FrameStack) -> None:
        if not isinstance(payload, FrameStack):
            raise InvalidInputError(f"'{self.spec.id}' expects a video or scan series")

    def summarize_input(self, payload: FrameStack) -> dict[str, Any]:
        width, height = payload.size
        return {"type": "stack", "frames": len(payload.frames), "width": width, "height": height}

    def _recognise(self, payload: FrameStack, loaded: LoadedModel) -> None:
        wanted = f" {self.spec.image_hint}" if self.spec.image_hint else ""
        if is_blank(payload.frames):
            raise InvalidInputError(f"There is nothing to see in this picture.{wanted}")
        known = self.models.familiar()
        if self.spec.id not in known or self.models.eye is None:
            return
        seen = glance(payload.frames, self.models.eye)
        far = {d: unlike(seen, k) for d, k in known.items()}
        own, nearest = far[self.spec.id], min(far, key=far.__getitem__)
        if own > 1 or own > CLEARER * far[nearest]:
            logger.info("Unfamiliar picture refused", extra={"disease": self.spec.id, "distance": round(own, 2), "nearest": nearest})
            raise InvalidInputError(f"This does not look like the pictures this check can read.{wanted}")

    def _run(self, payload: FrameStack, loaded: LoadedModel) -> dict[str, Any]:
        start, keep = loaded.manifest["threshold"], loaded.manifest["keep_threshold"]
        detections = [loaded.model.detect(i, frame, keep) for i, frame in enumerate(payload.frames)]
        tracks = track(detections, start_score=start, keep_score=keep, min_length=loaded.manifest.get("min_track", 2))
        classes = [self._classify(t, loaded.manifest) for t in tracks]
        strongest = max((d.score for frame in detections for d in frame), default=0.0)
        width, height = payload.size
        return {
            "score": tracks[0].score if tracks else min(strongest, start),
            # The most serious finding decides the result.
            "label": max(classes, key=self._findings.index, default=None),
            "tracks": [_finding(t, c.name if len(self._findings) > 1 else None) for t, c in zip(tracks, classes, strict=True)],
            "frames": FrameSet(count=len(payload.frames), width=width, height=height, step=payload.step),
            "features": describe(payload),
        }

    def _classify(self, found: Track, manifest: dict[str, Any]) -> ClassLabel:
        if len(self._findings) == 1:
            return self._findings[0]
        strongest = max(found.detections, key=lambda d: d.score)
        serious = strongest.kinds[-1] / max(sum(strongest.kinds), 1e-9)
        return self._findings[-1] if serious >= manifest["serious_from"] else self._findings[0]


class ImageDetector(StackDetector):
    """The same, for conditions seen on one image."""

    def validate(self, payload: FrameStack) -> None:
        super().validate(payload)
        if len(payload.frames) > 1:
            raise InvalidInputError("Upload one image at a time")


class PhotoDetector(ImageDetector):
    """Sorts one picture into kinds and shows which parts of it decided."""

    def _run(self, payload: FrameStack, loaded: LoadedModel) -> dict[str, Any]:
        kinds, threshold = loaded.manifest["kinds"], loaded.manifest["threshold"]
        maps = loaded.model.maps(payload.frames[0])
        shares = probabilities(maps.mean(axis=(1, 2))[None], loaded.manifest["calibration"])[0]
        score = float(sum(s for s, k in zip(shares, kinds, strict=True) if k["flagged"]))
        order = np.argsort(-shares)
        found = next(i for i in order if kinds[i]["flagged"]) if score >= threshold else None
        shown = order[0] if found is None else found
        width, height = payload.size
        return {
            "score": min(score, 1.0),
            "label": None if found is None else next(c for c in self._findings if c.key == kinds[found]["key"]),
            "kinds": [KindShare(name=kinds[i]["name"], share=round(float(shares[i]), 4), flagged=kinds[i]["flagged"])
                      for i in [shown, *(i for i in order if i != shown)]],
            "heat": _heat(maps, shown),
            "frames": FrameSet(count=1, width=width, height=height, step=1),
            "features": describe(payload),
        }  # fmt: skip


class SignalDetector(Detector):
    """Judges a recording beat by beat or second by second, and marks the ones that stand out."""

    def validate(self, payload: Recording) -> None:
        if not isinstance(payload, Recording):
            raise InvalidInputError(f"'{self.spec.id}' expects a recording")

    def summarize_input(self, payload: Recording) -> dict[str, Any]:
        return {"type": "signal", "seconds": round(payload.seconds, 1), "rate": payload.rate}

    def _run(self, payload: Recording, loaded: LoadedModel) -> dict[str, Any]:
        reader, manifest = READERS[self.spec.id], loaded.manifest
        pieces, measured = reader.read(payload)
        if not len(pieces):
            raise InvalidInputError(f"No clear {reader.piece}s were found in this recording")
        shares = loaded.model.predict_proba(measured)
        kinds = manifest["kinds"]
        unusual = shares[:, [k["flagged"] for k in kinds]].sum(axis=1)
        marked = unusual >= manifest["piece_threshold"]
        shares[:, [not k["flagged"] for k in kinds]] = -1
        kind = shares.argmax(axis=1)
        share = float(marked.mean())
        found = np.bincount(kind[marked], minlength=len(kinds)) if marked.any() else None
        return {
            "score": share,
            "label": next(c for c in self._findings if c.key == kinds[int(found.argmax())]["key"])
            if found is not None and share >= manifest["threshold"]
            else None,
            "trace": Trace(
                rate=SHOWN_RATE,
                seconds=round(payload.seconds, 2),
                points=_drawn(payload),
                pieces=len(pieces),
                marked=int(marked.sum()),
                pulse=round(60 * reader.rate / float(np.median(np.diff(pieces[:, 0])))) if reader.piece == "beat" else None,
                marks=_marks(pieces / reader.rate, marked, unusual, [kinds[k]["name"] for k in kind]),
            ),
            "features": describe_trace(payload, len(pieces)),
        }


def describe_trace(recording: Recording, pieces: int) -> dict[str, float]:
    """Two numbers about a recording that drift monitoring compares."""
    v = recording.values.astype(np.float64)
    return {
        "pieces_per_minute": round(60 * pieces / recording.seconds, 1),
        "peakedness": round(float(np.mean(((v - v.mean()) / (v.std() + 1e-9)) ** 4)), 3),
    }


def _drawn(recording: Recording) -> list[float]:
    points = recording.at(SHOWN_RATE).astype(np.float64)
    points = points - np.median(points)
    return np.round(points / max(float(np.percentile(np.abs(points), 99.7)), 1e-9), 3).tolist()


def _marks(times: np.ndarray, marked: np.ndarray, scores: np.ndarray, kinds: list[str]) -> list[TraceMark]:
    """Neighbours of the same kind that touch become one mark."""
    marks: list[TraceMark] = []
    for i in np.flatnonzero(marked):
        start, end = (round(float(t), 3) for t in times[i])
        score = round(float(scores[i]), 4)
        if marks and marks[-1].kind == kinds[i] and start - marks[-1].end < 0.02:
            marks[-1] = TraceMark(start=marks[-1].start, end=end, kind=kinds[i], score=max(score, marks[-1].score))
        else:
            marks.append(TraceMark(start=start, end=end, kind=kinds[i], score=score))
    return marks


def _heat(maps: np.ndarray, kind: int) -> list[list[float]]:
    """Where the picture speaks for this kind more than for the others."""
    lead = np.clip(maps[kind] - np.delete(maps, kind, axis=0).mean(axis=0), 0, None)
    return np.round(lead / max(float(lead.max()), 1e-6), 2).tolist()


def _finding(t: Track, kind: str | None) -> FindingTrack:
    def area(box: tuple[float, float, float, float]) -> float:
        return (box[2] - box[0]) * (box[3] - box[1])

    return FindingTrack(
        id=t.id,
        kind=kind,
        score=round(t.score, 4),
        first=t.detections[0].frame,
        last=t.last.frame,
        largest=max(t.detections, key=lambda d: area(d.box)).frame,
        boxes=[FrameBox(frame=d.frame, box=d.box, score=round(d.score, 4)) for d in t.detections],
    )
