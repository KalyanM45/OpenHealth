from fastapi import APIRouter

from app.api.deps import ContainerDep
from app.monitoring.service import ModelHealth

router = APIRouter(tags=["operations"])


@router.get("/health")
def health(container: ContainerDep) -> dict:
    served = {d.spec.id: (container.models.pointer(d.spec.id) or {}).get("version") for d in container.detectors}
    return {
        "status": "ok" if container.queue.running else "degraded",
        "version": container.settings.version,
        "environment": container.settings.environment,
        "queue": container.queue.stats(),
        "models": served,
        "insights_provider": container.insights.name,
    }


@router.get("/monitoring")
async def monitoring(container: ContainerDep) -> list[ModelHealth]:
    return await container.monitoring.report()


@router.get("/models/{disease_id}/versions")
def model_versions(disease_id: str, container: ContainerDep) -> dict:
    """Every registered version with its full evaluation, newest first, and which one is live."""
    container.detectors.get(disease_id)
    return {"serving": container.models.pointer(disease_id), "versions": container.models.versions(disease_id)}
