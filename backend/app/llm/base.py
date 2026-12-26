from abc import ABC, abstractmethod
from collections.abc import AsyncIterator, Sequence
from typing import Literal

from pydantic import BaseModel

from app.core.exceptions import OpenHealthError
from app.core.logging import get_logger

logger = get_logger("llm")


class LanguageModelError(OpenHealthError):
    status_code = 502
    code = "language_model_failed"


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    text: str
    #: JPEG files, as they are.
    images: list[bytes] = []


class ChatModel(ABC):
    """A language model that can look at pictures and writes its answer piece by piece."""

    #: Shown to people, such as "Nemotron".
    name: str
    #: The company that receives what is sent. None when it stays on this computer.
    sent_to: str | None

    @abstractmethod
    def stream(self, instructions: str, turns: Sequence[Turn]) -> AsyncIterator[str]:
        """Yields text. Raises LanguageModelError when the model cannot answer."""

    @abstractmethod
    async def ready(self) -> bool: ...

    async def close(self) -> None:
        return None


class ModelChain:
    """The first model that is ready answers. If it fails before its first word, the next one takes over."""

    def __init__(self, models: Sequence[ChatModel]) -> None:
        self.models = list(models)

    async def ready(self) -> list[ChatModel]:
        return [m for m in self.models if await m.ready()]

    async def stream(self, instructions: str, turns: Sequence[Turn]) -> AsyncIterator[tuple[ChatModel, str]]:
        for model in await self.ready():
            begun = False
            try:
                async for piece in model.stream(instructions, turns):
                    begun = True
                    yield model, piece
            except LanguageModelError as exc:
                logger.warning("Language model failed", extra={"model": model.name, "begun": begun, "reason": exc.message})
                if begun:
                    raise
                continue
            if begun:
                return
        raise LanguageModelError("No language model could answer")

    async def close(self) -> None:
        for model in self.models:
            await model.close()
