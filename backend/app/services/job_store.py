"""SQLite storage for analyses. Monitoring reads the same rows, so deleting an analysis removes every trace of it."""

import asyncio
import json
import shutil
import sqlite3
import threading
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, TypeVar

import cv2

from app.core.exceptions import JobNotFoundError
from app.core.logging import get_logger
from app.domain.schemas import AnalysisJob, JobError, JobStatus
from app.vision.frames import FrameStack

logger = get_logger("store")

T = TypeVar("T")

SCHEMA = """
CREATE TABLE IF NOT EXISTS analyses (
    id TEXT PRIMARY KEY,
    disease_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL,
    model_version TEXT,
    flagged INTEGER,
    score REAL,
    inference_ms REAL,
    feedback TEXT,
    features TEXT,
    job TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS analyses_recent ON analyses (disease_id, created_at DESC);
"""


class JobStore:
    def __init__(self, data_dir: Path, retention_days: int) -> None:
        data_dir.mkdir(parents=True, exist_ok=True)
        self.frames_dir = data_dir / "frames"
        self.retention_days = retention_days
        self._db = sqlite3.connect(data_dir / "openhealth.db", check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.executescript(SCHEMA)
        self._lock = threading.Lock()

    async def _call(self, fn: Callable[[sqlite3.Connection], T]) -> T:
        def run() -> T:
            with self._lock, self._db:
                return fn(self._db)

        return await asyncio.to_thread(run)

    def close(self) -> None:
        with self._lock:
            self._db.close()

    async def recover(self) -> None:
        """At start-up: fail jobs a restart interrupted and delete analyses past their retention date."""

        def stale(db: sqlite3.Connection) -> tuple[list[str], list[str]]:
            cutoff = (datetime.now(UTC) - timedelta(days=self.retention_days)).isoformat()
            unfinished = [r["job"] for r in db.execute("SELECT job FROM analyses WHERE status IN ('queued', 'running')")]
            expired = [r["id"] for r in db.execute("SELECT id FROM analyses WHERE created_at < ?", (cutoff,))]
            return unfinished, expired

        unfinished, expired = await self._call(stale)
        for raw in unfinished:
            job = AnalysisJob.model_validate_json(raw)
            await self.update(
                job.id,
                status=JobStatus.FAILED,
                finished_at=datetime.now(UTC),
                error=JobError(code="interrupted", message="The server restarted before this analysis finished. Please run it again."),
            )
        for job_id in expired:
            await self.delete(job_id)
        if unfinished or expired:
            logger.info("Recovered after start-up", extra={"interrupted": len(unfinished), "expired": len(expired)})

    async def add(self, job: AnalysisJob) -> None:
        await self._call(
            lambda db: db.execute(
                "INSERT INTO analyses (id, disease_id, created_at, status, job) VALUES (?, ?, ?, ?, ?)",
                (job.id, job.disease_id, job.created_at.isoformat(), job.status, job.model_dump_json()),
            )
        )

    async def get(self, job_id: str) -> AnalysisJob:
        return await self._call(lambda db: self._get(db, job_id))

    @staticmethod
    def _get(db: sqlite3.Connection, job_id: str) -> AnalysisJob:
        row = db.execute("SELECT job FROM analyses WHERE id = ?", (job_id,)).fetchone()
        if row is None:
            raise JobNotFoundError("This analysis was not found. It may have been deleted or expired.")
        return AnalysisJob.model_validate_json(row["job"])

    async def update(self, job_id: str, *, features: dict[str, float] | None = None, **changes: Any) -> AnalysisJob:
        def run(db: sqlite3.Connection) -> AnalysisJob:
            job = self._get(db, job_id).model_copy(update=changes)
            p = job.result.prediction if job.result else None
            db.execute(
                """UPDATE analyses SET status = ?, job = ?, feedback = ?, model_version = ?, flagged = ?, score = ?,
                   inference_ms = ?, features = COALESCE(?, features) WHERE id = ?""",
                (
                    job.status,
                    job.model_dump_json(),
                    job.feedback,
                    p.model_version if p else None,
                    int(not p.label.is_normal) if p else None,
                    p.score if p else None,
                    p.inference_ms if p else None,
                    json.dumps(features) if features is not None else None,
                    job_id,
                ),
            )
            return job

        return await self._call(run)

    async def delete(self, job_id: str) -> None:
        def run(db: sqlite3.Connection) -> None:
            self._get(db, job_id)
            db.execute("DELETE FROM analyses WHERE id = ?", (job_id,))
            shutil.rmtree(self.frames_dir / job_id, ignore_errors=True)

        await self._call(run)
        logger.info("Analysis deleted", extra={"job_id": job_id})

    async def history(self, limit: int = 50, disease_id: str | None = None) -> list[AnalysisJob]:
        rows = await self._call(
            lambda db: db.execute(
                "SELECT job FROM analyses WHERE ? IS NULL OR disease_id = ? ORDER BY created_at DESC LIMIT ?",
                (disease_id, disease_id, limit),
            ).fetchall()
        )
        return [AnalysisJob.model_validate_json(r["job"]) for r in rows]

    async def recent(self, disease_id: str, model_version: str, limit: int = 500) -> list[dict[str, Any]]:
        """Finished analyses by one model version, for monitoring."""
        rows = await self._call(
            lambda db: db.execute(
                """SELECT flagged, score, inference_ms, feedback, features FROM analyses
                   WHERE disease_id = ? AND model_version = ? AND status = 'succeeded' ORDER BY created_at DESC LIMIT ?""",
                (disease_id, model_version, limit),
            ).fetchall()
        )
        return [{**dict(r), "features": json.loads(r["features"] or "{}")} for r in rows]

    async def save_frames(self, job_id: str, stack: FrameStack, max_side: int = 768) -> None:
        def run() -> None:
            folder = self.frames_dir / job_id
            folder.mkdir(parents=True, exist_ok=True)
            for i, frame in enumerate(stack.frames):
                scale = min(1.0, max_side / max(frame.shape))
                if scale < 1:
                    frame = cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
                if frame.ndim == 3:
                    frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
                (folder / f"{i}.jpg").write_bytes(cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 90])[1].tobytes())

        await asyncio.to_thread(run)

    async def frame_path(self, job_id: str, index: int) -> Path:
        await self.get(job_id)  # only ids we issued ever reach the file system
        path = self.frames_dir / job_id / f"{index}.jpg"
        if not path.is_file():
            raise JobNotFoundError("This frame does not exist")
        return path
