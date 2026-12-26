from abc import ABC, abstractmethod

from app.core.logging import get_logger
from app.domain.schemas import DiseaseSpec, InsightResult, PatientContext, Prediction

logger = get_logger("insights")


class InsightProvider(ABC):
    """Turns a prediction into structured guidance (overview, next steps, treatments, lifestyle...)."""

    name: str

    @abstractmethod
    async def generate(self, spec: DiseaseSpec, prediction: Prediction, patient: PatientContext | None) -> InsightResult: ...


class FallbackInsightProvider(InsightProvider):
    """Tries the primary provider and falls back to the secondary on any failure (chain of responsibility)."""

    def __init__(self, primary: InsightProvider, fallback: InsightProvider) -> None:
        self.primary = primary
        self.fallback = fallback
        self.name = f"{primary.name}+{fallback.name}"

    async def generate(self, spec: DiseaseSpec, prediction: Prediction, patient: PatientContext | None) -> InsightResult:
        try:
            return await self.primary.generate(spec, prediction, patient)
        except Exception as exc:  # noqa: BLE001 - any provider failure triggers the fallback
            logger.warning("Primary insight provider %s failed, using %s: %s", self.primary.name, self.fallback.name, exc)
            return await self.fallback.generate(spec, prediction, patient)
