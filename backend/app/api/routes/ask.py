from fastapi import APIRouter

from app.api.deps import ContainerDep
from app.tools.ask import Answer, Question

router = APIRouter(tags=["ask"])


@router.post("/ask")
async def ask(body: Question, container: ContainerDep) -> Answer:
    return await container.ask.answer(body.question)
