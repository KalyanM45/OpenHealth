"""Web search for the chat. Only the search words leave the computer, never the conversation or a picture."""

from abc import ABC, abstractmethod
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel

from app.core.logging import get_logger

logger = get_logger("llm.search")

LONGEST = 1200


class WebPage(BaseModel):
    title: str
    url: str
    text: str

    @property
    def site(self) -> str:
        return (urlsplit(self.url).hostname or "").removeprefix("www.")


class WebSearch(ABC):
    @abstractmethod
    async def find(self, words: str) -> list[WebPage]:
        """Pages for the search words. Empty when nothing is found or the search does not work."""

    async def close(self) -> None:
        return None


class OllamaWebSearch(WebSearch):
    """https://docs.ollama.com/capabilities/web-search. It works with every model, not only those in Ollama."""

    def __init__(self, api_key: str, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._http = httpx.AsyncClient(
            base_url="https://ollama.com/api/", headers={"Authorization": f"Bearer {api_key}"}, timeout=10, transport=transport
        )

    async def find(self, words: str) -> list[WebPage]:
        try:
            response = await self._http.post("web_search", json={"query": words, "max_results": 4})
            response.raise_for_status()
            rows = response.json()["results"]
            pages = [WebPage(title=str(r["title"])[:160], url=str(r["url"]), text=str(r["content"])[:LONGEST]) for r in rows]
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            logger.warning("Web search failed", extra={"reason": type(exc).__name__})
            return []
        # The address becomes a link in the app, so nothing but a web address may pass.
        return [p for p in pages if urlsplit(p.url).scheme in ("http", "https") and p.site]

    async def close(self) -> None:
        await self._http.aclose()
