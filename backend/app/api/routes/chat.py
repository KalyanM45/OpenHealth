from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.api.deps import ContainerDep
from app.services.chat import ChatRequest, as_lines

router = APIRouter(prefix="/chat", tags=["chat"])


@router.get("")
async def chat_status(container: ContainerDep) -> dict[str, Any]:
    """Which model answers, and who receives what is typed."""
    return await container.chat.status()


@router.post("")
async def chat(body: ChatRequest, container: ContainerDep) -> StreamingResponse:
    events = await container.chat.reply(body)

    async def lines() -> AsyncIterator[str]:
        async for event in events:
            yield as_lines(event)

    return StreamingResponse(lines(), media_type="text/event-stream", headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
