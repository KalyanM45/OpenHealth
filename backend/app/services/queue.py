"""Bounded asyncio work queue with a fixed pool of worker tasks.

Requests enqueue work and return immediately; workers process jobs concurrently up to ``workers`` at a
time, which protects the model servers from bursts. Each job runs under a timeout and failures are
reported through the task's ``on_failure`` callback instead of crashing the worker.
"""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from app.core.exceptions import InvalidInputError, QueueFullError
from app.core.logging import get_logger, request_id_var

logger = get_logger("queue")


@dataclass(frozen=True)
class QueueTask:
    id: str
    run: Callable[[], Awaitable[None]]
    on_failure: Callable[[BaseException], Awaitable[None]]
    request_id: str = "-"


class AsyncJobQueue:
    def __init__(self, workers: int = 2, max_size: int = 100, timeout_seconds: float = 120.0) -> None:
        if workers < 1:
            raise ValueError("workers must be >= 1")
        self.worker_count = workers
        self.timeout_seconds = timeout_seconds
        self._queue: asyncio.Queue[QueueTask] = asyncio.Queue(maxsize=max_size)
        self._workers: list[asyncio.Task[None]] = []
        self.processed = 0
        self.failed = 0
        self.active = 0

    @property
    def running(self) -> bool:
        return bool(self._workers)

    async def start(self) -> None:
        if self.running:
            return
        self._workers = [asyncio.create_task(self._worker(i), name=f"openhealth-worker-{i}") for i in range(self.worker_count)]
        logger.info("Job queue started with %d workers", self.worker_count)

    async def stop(self, drain: bool = True, drain_timeout: float = 10.0) -> None:
        if drain:
            try:
                await asyncio.wait_for(self._queue.join(), timeout=drain_timeout)
            except TimeoutError:
                logger.warning("Queue drain timed out with %d jobs pending", self._queue.qsize())
        for worker in self._workers:
            worker.cancel()
        await asyncio.gather(*self._workers, return_exceptions=True)
        self._workers = []
        logger.info("Job queue stopped")

    def submit(self, task: QueueTask) -> int:
        """Enqueue a task and return its position in the queue."""
        try:
            self._queue.put_nowait(task)
        except asyncio.QueueFull:
            raise QueueFullError("The analysis queue is full, please retry shortly") from None
        logger.info("Job enqueued", extra={"job_id": task.id, "queue_size": self._queue.qsize()})
        return self._queue.qsize()

    def stats(self) -> dict[str, int]:
        return {
            "workers": self.worker_count,
            "queued": self._queue.qsize(),
            "active": self.active,
            "processed": self.processed,
            "failed": self.failed,
        }

    async def _worker(self, index: int) -> None:
        while True:
            task = await self._queue.get()
            token = request_id_var.set(task.request_id)
            self.active += 1
            try:
                await asyncio.wait_for(task.run(), timeout=self.timeout_seconds)
                self.processed += 1
            except asyncio.CancelledError:
                raise
            except BaseException as exc:  # noqa: BLE001 - a worker must survive any job failure
                self.failed += 1
                if isinstance(exc, InvalidInputError):
                    logger.info("Job %s refused its input: %s", task.id, exc.message)  # nothing is wrong with the server
                else:
                    logger.error("Job %s failed in worker %d: %r", task.id, index, exc, exc_info=not isinstance(exc, TimeoutError))
                try:
                    await task.on_failure(exc)
                except Exception:
                    logger.exception("on_failure callback raised for job %s", task.id)
            finally:
                self.active -= 1
                request_id_var.reset(token)
                self._queue.task_done()
