"""All detectors, looked up by condition id."""

from collections.abc import Iterable, Iterator

from app.core.exceptions import DiseaseNotFoundError
from app.detectors.base import Detector, StackDetector, TabularDetector
from app.detectors.catalog import DEFINITIONS
from app.domain.schemas import DiseaseSpec, DiseaseSummary, Modality, ModelCard
from app.models.registry import ModelRegistry

KINDS: dict[Modality, type[Detector]] = {Modality.STACK: StackDetector, Modality.TABULAR: TabularDetector}


def model_card(manifest: dict) -> ModelCard:
    evaluation, data = manifest["evaluation"], manifest["data"]
    return ModelCard(
        version=manifest["version"],
        algorithm=manifest["algorithm"],
        trained_at=manifest["trained_at"],
        threshold=manifest["threshold"],
        method=evaluation["method"],
        metrics={k: v for k, v in evaluation.items() if isinstance(v, int | float)},
        ci95=evaluation["ci95"],
        data_title=data["title"],
        data_url=data["url"],
        people=data["people"],
        population=data["population"],
        caveats=data["caveats"],
    )


class DetectorRegistry:
    def __init__(self, models: ModelRegistry, definitions: Iterable[DiseaseSpec] = DEFINITIONS) -> None:
        self.models = models
        self._detectors = {spec.id: KINDS[spec.modality](spec, models) for spec in definitions}

    def get(self, disease_id: str) -> Detector:
        try:
            return self._detectors[disease_id]
        except KeyError:
            raise DiseaseNotFoundError(f"Unknown disease '{disease_id}'") from None

    def __iter__(self) -> Iterator[Detector]:
        return iter(self._detectors.values())

    def summary(self, disease_id: str) -> DiseaseSummary:
        spec = self.get(disease_id).spec
        manifest = self.models.manifest(disease_id)
        return DiseaseSummary(
            **spec.model_dump(),
            model=model_card(manifest) if manifest else None,
            typical={k: (v["edges"][0], v["edges"][-1]) for k, v in manifest["reference"].items() if v.get("edges")}
            if manifest
            else {},
            samples=list(self.models.samples(disease_id)),
        )
