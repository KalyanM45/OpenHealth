import asyncio
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, Response

from app.api.deps import ContainerDep
from app.core.exceptions import SampleNotFoundError
from app.detectors.catalog import PLANNED
from app.domain.schemas import Catalog, DiseaseSpec, DiseaseSummary, Modality
from app.signals.recording import load_recording, sketch
from app.vision.frames import contact_sheet, load_frames

router = APIRouter(tags=["conditions"])


@router.get("/catalog")
def get_catalog(container: ContainerDep) -> Catalog:
    """Everything covered or planned, from head to toe."""
    return Catalog(ready=[container.detectors.summary(d.spec.id) for d in container.detectors], planned=PLANNED)


@router.get("/diseases/{disease_id}")
def get_disease(disease_id: str, container: ContainerDep) -> DiseaseSummary:
    return container.detectors.summary(disease_id)


def _rate(spec: DiseaseSpec) -> float | None:
    return (spec.rate or 250) if spec.modality is Modality.SIGNAL else None


@lru_cache(maxsize=64)
def _preview(path: Path, max_frames: int, color: bool, rate: float | None) -> bytes:
    # Samples live in the folder of one model version and never change.
    if rate:
        return sketch(load_recording([(path.name, path.read_bytes())], rate))
    return contact_sheet(load_frames([(path.name, path.read_bytes())], max_frames, color=color))


@router.get("/diseases/{disease_id}/samples/{sample}", response_class=Response)
async def get_sample_preview(disease_id: str, sample: str, container: ContainerDep) -> Response:
    """The frames of an example side by side, as one JPEG of square tiles."""
    spec = container.detectors.get(disease_id).spec
    path = container.models.samples(disease_id).get(sample)
    if path is None:
        raise SampleNotFoundError(f"There is no sample called '{sample}'")
    image = await asyncio.to_thread(_preview, path, container.settings.max_frames, spec.color, _rate(spec))
    return Response(image, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=3600"})
