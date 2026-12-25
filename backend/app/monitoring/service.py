"""Live health of each served model: input drift, flag rate, speed and agreement with confirmed diagnoses."""

from typing import Any, Literal

import numpy as np
from pydantic import BaseModel

from app.core.logging import get_logger
from app.detectors.registry import DetectorRegistry
from app.monitoring import drift
from app.monitoring.metrics import DRIFT
from app.services.job_store import JobStore

logger = get_logger("monitoring")

# PSI is noisy on small samples; below this it would raise false alarms.
MIN_SAMPLE = 100


class FeatureDrift(BaseModel):
    label: str
    psi: float
    status: Literal["stable", "watch", "shifted"]


class ModelHealth(BaseModel):
    disease_id: str
    name: str
    version: str
    analyses: int
    needed_for_drift: int
    drift: list[FeatureDrift]
    flag_rate: float | None
    median_ms: float | None
    confirmed: int
    agreed: int


class MonitoringService:
    def __init__(self, detectors: DetectorRegistry, store: JobStore) -> None:
        self.detectors = detectors
        self.store = store

    async def report(self) -> list[ModelHealth]:
        models = []
        for detector in self.detectors:
            manifest = self.detectors.models.manifest(detector.spec.id)
            if manifest:
                rows = await self.store.recent(detector.spec.id, manifest["version"])
                models.append(self._health(detector.spec.id, detector.spec.name, manifest, rows))
        return models

    def _health(self, disease_id: str, name: str, manifest: dict[str, Any], rows: list[dict[str, Any]]) -> ModelHealth:
        labels = {f.name: f.label for f in self.detectors.get(disease_id).spec.features}
        found = []
        if len(rows) >= MIN_SAMPLE:
            for feature, reference in manifest["reference"].items():
                value = drift.psi([r["features"][feature] for r in rows if feature in r["features"]], reference)
                found.append(
                    FeatureDrift(label=labels.get(feature, feature.capitalize()), psi=round(value, 3), status=drift.status(value))
                )
            found.sort(key=lambda f: f.psi, reverse=True)
            DRIFT.labels(disease_id).set(found[0].psi)
            if found[0].status == "shifted":
                logger.warning("Input drift", extra={"disease": disease_id, "feature": found[0].label, "psi": found[0].psi})
        confirmed = [r for r in rows if r["feedback"]]
        return ModelHealth(
            disease_id=disease_id,
            name=name,
            version=manifest["version"],
            analyses=len(rows),
            needed_for_drift=max(0, MIN_SAMPLE - len(rows)),
            drift=found,
            flag_rate=sum(r["flagged"] for r in rows) / len(rows) if rows else None,
            median_ms=float(np.median([r["inference_ms"] for r in rows])) if rows else None,
            confirmed=len(confirmed),
            agreed=sum((r["feedback"] == "present") == bool(r["flagged"]) for r in confirmed),
        )
