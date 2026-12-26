"""Orchestrates an analysis: validate, queue, detect, write the report, store."""

import uuid
from datetime import UTC, datetime
from typing import Any

from app.core.exceptions import OpenHealthError
from app.core.logging import get_logger, request_id_var
from app.detectors.base import Detector
from app.detectors.registry import DetectorRegistry
from app.domain.schemas import AnalysisJob, AnalysisResult, JobError, JobStage, JobStatus, PatientContext
from app.insights.base import InsightProvider
from app.monitoring.metrics import ANALYSES, INFERENCE_SECONDS, INSIGHTS, QUEUE_DEPTH
from app.services.job_store import JobStore
from app.services.queue import AsyncJobQueue, QueueTask
from app.vision.frames import FrameStack

logger = get_logger("analysis")


def _now() -> datetime:
    return datetime.now(UTC)


class AnalysisService:
    def __init__(self, detectors: DetectorRegistry, queue: AsyncJobQueue, store: JobStore, insights: InsightProvider) -> None:
        self.detectors = detectors
        self.queue = queue
        self.store = store
        self.insights = insights

    async def submit(
        self, disease_id: str, payload: Any, patient: PatientContext | None = None, sample: str | None = None
    ) -> AnalysisJob:
        detector = self.detectors.get(disease_id)
        # Fail fast on bad input so the client gets a 422 rather than a failed job.
        detector.validate(payload)
        job = AnalysisJob(
            id=uuid.uuid4().hex,
            disease_id=disease_id,
            disease_name=detector.spec.name,
            created_at=_now(),
            input_summary=detector.summarize_input(payload),
            patient=patient,
            sample=sample,
        )
        await self.store.add(job)
        try:
            self.queue.submit(
                QueueTask(
                    id=job.id,
                    run=lambda: self._process(job.id, detector, payload, patient),
                    on_failure=lambda exc: self._fail(job, exc),
                    request_id=request_id_var.get(),
                )
            )
        except OpenHealthError:
            await self.store.delete(job.id)  # the caller gets a 503, so leave no job behind that never runs
            raise
        QUEUE_DEPTH.set(self.queue.stats()["queued"])
        return job

    async def _process(self, job_id: str, detector: Detector, payload: Any, patient: PatientContext | None) -> None:
        QUEUE_DEPTH.set(self.queue.stats()["queued"])
        await self.store.update(job_id, status=JobStatus.RUNNING, stage=JobStage.DETECTING, started_at=_now())
        if isinstance(payload, FrameStack):
            await self.store.save_frames(job_id, payload)
        outcome = await detector.predict(payload)
        prediction = outcome.prediction

        await self.store.update(job_id, stage=JobStage.GENERATING_INSIGHTS)
        insights = await self.insights.generate(detector.spec, prediction, patient)

        await self.store.update(
            job_id,
            status=JobStatus.SUCCEEDED,
            stage=JobStage.DONE,
            finished_at=_now(),
            result=AnalysisResult(prediction=prediction, insights=insights),
            features=outcome.features,
        )
        ANALYSES.labels(detector.spec.id, prediction.model_version, prediction.label.key).inc()
        INFERENCE_SECONDS.labels(detector.spec.id).observe(prediction.inference_ms / 1000)
        INSIGHTS.labels(insights.source).inc()
        logger.info("Analysis succeeded", extra={"job_id": job_id, "disease": detector.spec.id})

    async def _fail(self, job: AnalysisJob, exc: BaseException) -> None:
        if isinstance(exc, OpenHealthError):
            error = JobError(code=exc.code, message=exc.message)
        elif isinstance(exc, TimeoutError):
            error = JobError(code="timeout", message="The analysis took too long and was stopped")
        else:
            error = JobError(code="internal_error", message="The analysis failed unexpectedly")
        ANALYSES.labels(job.disease_id, "", "failed").inc()
        await self.store.update(job.id, status=JobStatus.FAILED, finished_at=_now(), error=error)
