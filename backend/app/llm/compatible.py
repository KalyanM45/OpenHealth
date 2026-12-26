"""Any server that speaks the OpenAI chat format: NVIDIA's API for Nemotron, and Ollama on this computer."""

import base64
import json
import re
import time
from collections.abc import AsyncIterator, Sequence
from typing import Any

import httpx

from app.llm.base import ChatModel, LanguageModelError, Turn

#: How long an answer to "is it there?" is believed, in seconds.
REMEMBER = 20


class CompatibleModel(ChatModel):
    def __init__(
        self,
        name: str,
        base_url: str,
        model: str,
        timeout_seconds: float,
        *,
        api_key: str | None = None,
        sent_to: str | None = None,
        extra: dict[str, Any] | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.name = name
        self.model = model
        self.sent_to = sent_to
        self.extra = extra or {}
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._http = httpx.AsyncClient(
            base_url=base_url, headers=headers, timeout=httpx.Timeout(timeout_seconds, connect=5), transport=transport
        )
        self._asked = (-REMEMBER * 2.0, False)

    async def ready(self) -> bool:
        when, answer = self._asked
        if time.monotonic() - when > REMEMBER:
            answer = await self._look()
            self._asked = (time.monotonic(), answer)
        return answer

    async def _look(self) -> bool:
        try:
            response = await self._http.get("models", timeout=3)
            return response.is_success and any(m.get("id") == self.model for m in response.json().get("data") or [])
        except (httpx.HTTPError, ValueError):
            return False

    async def stream(self, instructions: str, turns: Sequence[Turn]) -> AsyncIterator[str]:
        body = {
            "model": self.model,
            "stream": True,
            "max_tokens": 700,
            "temperature": 0.3,
            "messages": [{"role": "system", "content": instructions}, *map(self._message, turns)],
            **self.extra,
        }
        try:
            async with self._http.stream("POST", "chat/completions", json=body) as response:
                if not response.is_success:
                    raise LanguageModelError(f"The model answered with status {response.status_code}")
                async for piece in without_thoughts(self._pieces(response)):
                    yield piece
        except (httpx.HTTPError, httpx.StreamError) as exc:
            raise LanguageModelError(f"The model could not be reached: {type(exc).__name__}") from exc

    @staticmethod
    def _message(turn: Turn) -> dict[str, Any]:
        if not turn.images:
            return {"role": turn.role, "content": turn.text}
        pictures = [
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64.b64encode(i).decode()}"}} for i in turn.images
        ]
        return {"role": turn.role, "content": [*pictures, {"type": "text", "text": turn.text}]}

    @staticmethod
    async def _pieces(response: httpx.Response) -> AsyncIterator[str]:
        async for line in response.aiter_lines():
            data = line.removeprefix("data:").strip()
            if not line.startswith("data:") or data == "[DONE]":
                continue
            try:
                event = json.loads(data)
            except ValueError:
                continue
            if event.get("error"):
                raise LanguageModelError("The model stopped with an error")
            for choice in event.get("choices") or []:
                if text := (choice.get("delta") or {}).get("content"):
                    yield text

    async def close(self) -> None:
        await self._http.aclose()


async def without_thoughts(pieces: AsyncIterator[str]) -> AsyncIterator[str]:
    """Some models think aloud between <think> tags before they answer. Only the answer is passed on."""
    held, open_ = "", None
    async for piece in pieces:
        if open_ is False:
            yield piece
            continue
        held += piece
        if open_ is None:
            start = held.lstrip()
            if not start or ("<think>".startswith(start[:7]) and len(start) < 7):
                continue
            open_ = start.startswith("<think>")
        if open_:
            if "</think>" not in held:
                continue
            held = held.split("</think>", 1)[1]
        open_ = False
        if held := re.sub(r"^\s+", "", held):
            yield held
            held = ""
