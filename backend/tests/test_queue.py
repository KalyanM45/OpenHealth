import asyncio

import pytest

from app.core.exceptions import QueueFullError
from app.services.queue import AsyncJobQueue, QueueTask


def _task(task_id: str, run, failures: list | None = None) -> QueueTask:
    async def on_failure(exc: BaseException) -> None:
        if failures is not None:
            failures.append((task_id, type(exc)))

    return QueueTask(id=task_id, run=run, on_failure=on_failure)


async def test_workers_limit_concurrency() -> None:
    queue = AsyncJobQueue(workers=2, max_size=10)
    await queue.start()
    running, peak = 0, 0

    async def job() -> None:
        nonlocal running, peak
        running += 1
        peak = max(peak, running)
        await asyncio.sleep(0.02)
        running -= 1

    for i in range(6):
        queue.submit(_task(str(i), job))
    await queue.stop(drain=True)
    assert peak == 2
    assert queue.stats()["processed"] == 6


async def test_failures_and_timeouts_are_reported_and_worker_survives() -> None:
    queue = AsyncJobQueue(workers=1, max_size=10, timeout_seconds=0.05)
    await queue.start()
    failures: list = []
    done = asyncio.Event()

    async def boom() -> None:
        raise RuntimeError("bad model")

    async def slow() -> None:
        await asyncio.sleep(1)

    async def ok() -> None:
        done.set()

    queue.submit(_task("boom", boom, failures))
    queue.submit(_task("slow", slow, failures))
    queue.submit(_task("ok", ok, failures))
    await asyncio.wait_for(done.wait(), 2)
    await queue.stop()
    assert failures == [("boom", RuntimeError), ("slow", TimeoutError)]
    assert queue.stats()["failed"] == 2


async def test_full_queue_raises() -> None:
    queue = AsyncJobQueue(workers=1, max_size=1)

    async def noop() -> None: ...

    queue.submit(_task("a", noop))
    with pytest.raises(QueueFullError):
        queue.submit(_task("b", noop))
