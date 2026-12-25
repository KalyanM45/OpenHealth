from fastapi import APIRouter

from app.api.deps import ContainerDep
from app.detectors.catalog import PLANNED
from app.domain.schemas import Catalog, DiseaseSummary

router = APIRouter(tags=["conditions"])


@router.get("/catalog")
def get_catalog(container: ContainerDep) -> Catalog:
    """Everything covered or planned, from head to toe."""
    return Catalog(ready=[container.detectors.summary(d.spec.id) for d in container.detectors], planned=PLANNED)


@router.get("/diseases/{disease_id}")
def get_disease(disease_id: str, container: ContainerDep) -> DiseaseSummary:
    return container.detectors.summary(disease_id)
