"""Composition root: builds and owns every long-lived service."""

from dataclasses import dataclass

from app.core.config import Settings
from app.core.logging import get_logger
from app.detectors.registry import DetectorRegistry
from app.insights.base import FallbackInsightProvider, InsightProvider, TextWriter
from app.insights.knowledge_base import KnowledgeBaseInsightProvider
from app.models.registry import ModelRegistry
from app.monitoring.service import MonitoringService
from app.services.analysis import AnalysisService
from app.services.job_store import JobStore
from app.services.queue import AsyncJobQueue
from app.tools.ask import AskService
from app.tools.food import FoodService
from app.tools.medicines import DrugDatabase, MedicineNames, MedicineService, PackReader

logger = get_logger("container")


def build_insight_provider(settings: Settings) -> InsightProvider:
    knowledge_base = KnowledgeBaseInsightProvider()
    if not settings.gemini_api_key:
        logger.info("GEMINI_API_KEY not set - insights will come from the curated knowledge base")
        return knowledge_base
    try:
        from app.insights.gemini import GeminiInsightProvider

        gemini = GeminiInsightProvider(settings.gemini_api_key, settings.gemini_model, settings.llm_timeout_seconds)
    except Exception:
        logger.exception("Could not initialise Gemini - falling back to the knowledge base")
        return knowledge_base
    logger.info("LLM insights enabled with %s", settings.gemini_model)
    return FallbackInsightProvider(gemini, knowledge_base)


def build_writer(settings: Settings) -> TextWriter | None:
    if not settings.gemini_api_key:
        return None
    try:
        from app.insights.gemini import GeminiWriter

        return GeminiWriter(settings.gemini_api_key, settings.gemini_model, settings.llm_timeout_seconds)
    except Exception:
        logger.exception("Could not initialise Gemini - questions will be answered from the source pages only")
        return None


@dataclass
class Container:
    settings: Settings
    models: ModelRegistry
    detectors: DetectorRegistry
    queue: AsyncJobQueue
    store: JobStore
    analysis: AnalysisService
    monitoring: MonitoringService
    insights: InsightProvider
    medicines: MedicineService
    ask: AskService
    food: FoodService

    @classmethod
    def build(cls, settings: Settings) -> "Container":
        models = ModelRegistry(settings.registry_dir)
        detectors = DetectorRegistry(models)
        queue = AsyncJobQueue(settings.queue_workers, settings.queue_max_size, settings.job_timeout_seconds)
        store = JobStore(settings.data_dir, settings.retention_days)
        insights = build_insight_provider(settings)
        return cls(
            settings=settings,
            models=models,
            detectors=detectors,
            queue=queue,
            store=store,
            analysis=AnalysisService(detectors, queue, store, insights),
            monitoring=MonitoringService(detectors, store),
            insights=insights,
            medicines=MedicineService(MedicineNames(), DrugDatabase(), PackReader()),
            ask=AskService(build_writer(settings)),
            food=FoodService(),
        )

    async def startup(self) -> None:
        await self.store.recover()
        await self.queue.start()

    async def shutdown(self) -> None:
        await self.queue.stop()
        self.store.close()
