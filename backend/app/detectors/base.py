"""Detectors: one per input type. Each validates an input, runs the current model and explains the result."""

import asyncio
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from app.core.exceptions import InferenceError, InvalidInputError
from app.core.logging import get_logger
from app.domain.schemas import (
    Contribution,
    DiseaseSpec,
    FindingTrack,
    FrameBox,
    FrameSet,
    Prediction,
)
from app.models.registry import LoadedModel, ModelRegistry
from app.vision.frames import FrameStack, describe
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
        self._finding = next(c for c in spec.classes if not c.is_normal)

    @abstractmethod
    def validate(self, payload: Any) -> None:
        """Raise ``InvalidInputError`` when the payload cannot be analysed."""

    @abstractmethod
    def summarize_input(self, payload: Any) -> dict[str, Any]: ...

    @abstractmethod
    def _run(self, payload: Any, loaded: LoadedModel) -> dict[str, Any]:
        """Return the model-specific ``Prediction`` fields, including ``score``, and ``features``."""

    def _predict(self, payload: Any) -> Outcome:
        loaded = self.models.get(self.spec.id)
        started = time.perf_counter()
        try:
            fields = self._run(payload, loaded)
        except Exception as exc:
            raise InferenceError("The model could not analyse this input", details={"reason": str(exc)}) from exc
        elapsed = (time.perf_counter() - started) * 1000
        features = fields.pop("features")
        flagged = fields.pop("flagged")
        prediction = Prediction(
            label=self._finding if flagged else self._normal,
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
        # Row 0 is the person. Row i has value i swapped for the typical training value: the change is that value's effect.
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
            "flagged": bool(p[0] >= loaded.manifest["threshold"]),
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

    def _run(self, payload: FrameStack, loaded: LoadedModel) -> dict[str, Any]:
        start, keep = loaded.manifest["threshold"], loaded.manifest["keep_threshold"]
        detections = [loaded.model.detect(i, frame, keep) for i, frame in enumerate(payload.frames)]
        tracks = track(detections, start_score=start, keep_score=keep)
        strongest = max((d.score for frame in detections for d in frame), default=0.0)
        width, height = payload.size
        return {
            "score": tracks[0].score if tracks else min(strongest, start),
            "flagged": bool(tracks),
            "tracks": [_finding(t) for t in tracks],
            "frames": FrameSet(count=len(payload.frames), width=width, height=height, step=payload.step),
            "features": describe(payload),
        }


def _finding(t: Track) -> FindingTrack:
    def area(box: tuple[float, float, float, float]) -> float:
        return (box[2] - box[0]) * (box[3] - box[1])

    return FindingTrack(
        id=t.id,
        score=round(t.score, 4),
        first=t.detections[0].frame,
        last=t.last.frame,
        largest=max(t.detections, key=lambda d: area(d.box)).frame,
        boxes=[FrameBox(frame=d.frame, box=d.box, score=round(d.score, 4)) for d in t.detections],
    )
