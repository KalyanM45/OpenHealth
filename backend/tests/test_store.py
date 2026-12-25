from datetime import UTC, datetime, timedelta

import pytest

from app.core.exceptions import JobNotFoundError
from app.domain.schemas import AnalysisJob, JobStatus
from app.services.job_store import JobStore
from app.vision.frames import FrameStack
from tests.conftest import slices


def job(job_id: str, age_days: float = 0) -> AnalysisJob:
    created = datetime.now(UTC) - timedelta(days=age_days)
    return AnalysisJob(id=job_id, disease_id="brain-tumor", disease_name="Brain", created_at=created, input_summary={})


@pytest.fixture
def store(tmp_path):
    s = JobStore(tmp_path, retention_days=30)
    yield s
    s.close()


async def test_history_is_newest_first_and_filtered(store) -> None:
    for name, age in [("old", 2), ("new", 0), ("mid", 1)]:
        await store.add(job(name, age))
    assert [j.id for j in await store.history()] == ["new", "mid", "old"]
    assert [j.id for j in await store.history(limit=1)] == ["new"]
    assert await store.history(disease_id="other") == []


async def test_restart_fails_interrupted_jobs(store) -> None:
    await store.add(job("a"))
    await store.recover()
    restored = await store.get("a")
    assert restored.status is JobStatus.FAILED and restored.error.code == "interrupted"


async def test_delete_and_retention_remove_the_scan_too(store) -> None:
    for name, age in [("expired", 31), ("kept", 1), ("removed", 0)]:
        await store.add(job(name, age))
        await store.save_frames(name, FrameStack(slices(2), 1))
    await store.recover()
    await store.delete("removed")
    assert [p.name for p in store.frames_dir.iterdir()] == ["kept"]
    assert [j.id for j in await store.history()] == ["kept"]


async def test_frames_only_come_from_known_jobs(store) -> None:
    await store.add(job("a"))
    await store.save_frames("a", FrameStack(slices(1), 1))
    assert (await store.frame_path("a", 0)).is_file()
    for job_id, index in [("a", 1), ("a", -1), ("../a", 0)]:
        with pytest.raises(JobNotFoundError):
            await store.frame_path(job_id, index)
