"""Composition root: builds and owns every long-lived service."""

from dataclasses import dataclass

from app.core.config import Settings
from app.core.logging import get_logger
from app.detectors.registry import DetectorRegistry
from app.insights.base import FallbackInsightProvider, InsightProvider
from app.insights.knowledge_base import KnowledgeBaseInsightProvider
from app.llm.base import ChatModel, ModelChain
from app.llm.compatible import CompatibleModel
from app.llm.search import OllamaWebSearch
from app.models.registry import ModelRegistry
from app.monitoring.service import MonitoringService
from app.services.analysis import AnalysisService
from app.services.chat import ChatService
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


def build_chat_models(settings: Settings) -> ModelChain:
    models: list[ChatModel] = []
    if settings.nvidia_api_key:
        models.append(
            CompatibleModel(
                "Nemotron",
                settings.nvidia_url,
                settings.nvidia_model,
                settings.llm_timeout_seconds,
                api_key=settings.nvidia_api_key,
                sent_to="NVIDIA",
                extra={"chat_template_kwargs": {"enable_thinking": False}},
            )
        )
    if settings.ollama_url:
        local = settings.ollama_model.split(":")[0].capitalize()
        models.append(CompatibleModel(local, settings.ollama_url, settings.ollama_model, settings.ollama_timeout_seconds))
    logger.info("Chat models, first choice first", extra={"models": [m.name for m in models]})
    return ModelChain(models)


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
    chat: ChatService

    @classmethod
    def build(cls, settings: Settings) -> "Container":
        models = ModelRegistry(settings.registry_dir)
        detectors = DetectorRegistry(models)
        queue = AsyncJobQueue(settings.queue_workers, settings.queue_max_size, settings.job_timeout_seconds)
        store = JobStore(settings.data_dir, settings.retention_days)
        insights = build_insight_provider(settings)
        medicines = MedicineService(MedicineNames(), DrugDatabase(), PackReader())
        ask, food = AskService(), FoodService()
        return cls(
            settings=settings,
            models=models,
            detectors=detectors,
            queue=queue,
            store=store,
            analysis=AnalysisService(detectors, queue, store, insights),
            monitoring=MonitoringService(detectors, store),
            insights=insights,
            medicines=medicines,
            ask=ask,
            food=food,
            chat=ChatService(
                build_chat_models(settings),
                ask,
                store,
                detectors,
                food,
                medicines,
                OllamaWebSearch(settings.web_search_key) if settings.web_search_key else None,
            ),
        )

    async def startup(self) -> None:
        await self.store.recover()
        await self.queue.start()

    async def shutdown(self) -> None:
        await self.queue.stop()
        await self.chat.close()
        self.store.close()
