import asyncio
from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, Query, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.api.deps import ContainerDep
from app.core.exceptions import InvalidInputError, PayloadTooLargeError
from app.domain.schemas import AnalysisJob, PatientContext
from app.vision.frames import load_frames

router = APIRouter(prefix="/analyses", tags=["analyses"])


class TabularRequest(BaseModel):
    disease_id: str
    values: dict[str, float]
    patient: PatientContext | None = None


class SampleRequest(BaseModel):
    disease_id: str
    sample: str


class FeedbackRequest(BaseModel):
    diagnosis: Literal["present", "absent"]


class AnalysisCreated(BaseModel):
    job: AnalysisJob
    poll_url: str


def _created(job: AnalysisJob) -> AnalysisCreated:
    return AnalysisCreated(job=job, poll_url=f"/api/v1/analyses/{job.id}")


@router.post("/stack", status_code=status.HTTP_202_ACCEPTED)
async def create_stack_analysis(
    container: ContainerDep,
    disease_id: Annotated[str, Form()],
    files: Annotated[list[UploadFile], File(description="One video, ZIP or multi-page TIFF, or several image slices")],
) -> AnalysisCreated:
    container.detectors.get(disease_id)
    remaining = container.settings.max_upload_bytes
    contents: list[tuple[str, bytes]] = []
    for file in files:
        data = await file.read(remaining + 1)
        remaining -= len(data)
        if remaining < 0:
            raise PayloadTooLargeError(f"The upload is larger than {container.settings.max_upload_mb} MB")
        contents.append((file.filename or "upload", data))
    stack = await asyncio.to_thread(load_frames, contents, container.settings.max_frames)
    return _created(await container.analysis.submit(disease_id, stack))


@router.post("/sample", status_code=status.HTTP_202_ACCEPTED)
async def create_sample_analysis(body: SampleRequest, container: ContainerDep) -> AnalysisCreated:
    container.detectors.get(body.disease_id)
    path = container.models.samples(body.disease_id).get(body.sample)
    if path is None:
        raise InvalidInputError(f"There is no sample called '{body.sample}'")
    data = await asyncio.to_thread(path.read_bytes)
    stack = await asyncio.to_thread(load_frames, [(path.name, data)], container.settings.max_frames)
    return _created(await container.analysis.submit(body.disease_id, stack))


@router.post("/tabular", status_code=status.HTTP_202_ACCEPTED)
async def create_tabular_analysis(body: TabularRequest, container: ContainerDep) -> AnalysisCreated:
    return _created(await container.analysis.submit(body.disease_id, body.values, body.patient))


@router.get("")
async def list_analyses(
    container: ContainerDep, limit: Annotated[int, Query(ge=1, le=200)] = 50, disease_id: str | None = None
) -> list[AnalysisJob]:
    return await container.store.history(limit=limit, disease_id=disease_id)


@router.get("/{job_id}")
async def get_analysis(job_id: str, container: ContainerDep) -> AnalysisJob:
    return await container.store.get(job_id)


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_analysis(job_id: str, container: ContainerDep) -> None:
    await container.store.delete(job_id)


@router.get("/{job_id}/frames/{index}")
async def get_frame(job_id: str, index: int, container: ContainerDep) -> FileResponse:
    path = await container.store.frame_path(job_id, index)
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


@router.post("/{job_id}/feedback")
async def give_feedback(job_id: str, body: FeedbackRequest, container: ContainerDep) -> AnalysisJob:
    job = await container.store.get(job_id)
    if job.result is None:
        raise InvalidInputError("This analysis has no result to confirm")
    return await container.store.update(job_id, feedback=body.diagnosis)
