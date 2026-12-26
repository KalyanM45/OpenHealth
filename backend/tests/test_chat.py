import base64
import io
import json

import httpx
import pytest
from PIL import Image

from app.core.exceptions import InvalidInputError
from app.llm.base import ChatModel, LanguageModelError, ModelChain, Turn
from app.llm.compatible import CompatibleModel, without_thoughts
from app.llm.search import OllamaWebSearch, WebPage, WebSearch
from app.services.chat import MAX_FACTS, SEARCH, read_picture
from tests.conftest import HEALTHY, wait_for_job


class Script(ChatModel):
    """Says what it is told to and remembers what it was asked."""

    sent_to = None

    def __init__(self, *pieces: str, name: str = "Script", fails: bool = False, ready: bool = True) -> None:
        self.name, self.pieces, self.fails, self.is_ready = name, pieces, fails, ready
        self.instructions, self.turns = "", []

    async def ready(self) -> bool:
        return self.is_ready

    async def stream(self, instructions, turns):
        self.instructions, self.turns = instructions, list(turns)
        for piece in self.pieces:
            yield piece
        if self.fails:
            raise LanguageModelError("broken")


def data_url(size=(64, 64)) -> str:
    buffer = io.BytesIO()
    Image.new("RGB", size, "red").save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


async def talk(client, *texts: str, model: ChatModel | None = None, **more) -> list[dict]:
    client.container.chat.models = ModelChain([model] if model else [])
    messages = [{"role": "assistant" if i % 2 else "user", "text": t} for i, t in enumerate(texts)]
    response = await client.post("/api/v1/chat", json={"messages": messages, **more})
    assert response.status_code == 200, response.text
    return [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]


def text_of(events: list[dict]) -> str:
    return "".join(e["text"] for e in events if e["type"] == "text")


async def test_answers_from_the_page_that_fits(client):
    model = Script("Rest ", "and drink.")
    events = await talk(client, "how do I treat a migraine", model=model)
    assert [e["type"] for e in events] == ["start", "model", "text", "text", "done"]
    assert text_of(events) == "Rest and drink."
    assert events[0]["answer"]["topic"]["title"] == "Migraine"
    assert "MedlinePlus page: Migraine" in model.instructions


async def test_without_a_model_the_page_is_the_answer(client):
    events = await talk(client, "symptoms of migraine")
    assert [e["type"] for e in events] == ["start", "no_model", "done"]
    assert events[0]["answer"]["topic"]["title"] == "Migraine"
    assert (await client.get("/api/v1/chat")).json() == {"model": None, "sent_to": None, "web": False}


async def test_a_crisis_never_reaches_the_model(client):
    model = Script("no")
    events = await talk(client, "I want to die", model=model)
    assert events[0]["answer"]["crisis"] and [e["type"] for e in events] == ["start", "done"]
    assert model.turns == []


async def test_an_emergency_is_shown_first_in_every_tool(client):
    for kind in ("none", "food", "first-aid"):
        events = await talk(client, "he has chest pain", model=Script("Call."), context={"kind": kind, "id": "heart"})
        assert events[0]["answer"]["emergency"] == "heart-attack"


async def test_a_follow_up_keeps_its_subject(client):
    model = Script("Yes.")
    events = await talk(client, "what is migraine", "A headache.", "and how is it treated?", model=model)
    assert events[0]["answer"]["topic"]["title"] == "Migraine"
    assert [t.role for t in model.turns] == ["user", "assistant", "user"]


async def test_talks_about_a_scan_with_the_marked_picture(client):
    created = await client.post("/api/v1/analyses/sample", json={"disease_id": "brain-tumor", "sample": "patient-1"})
    job = await wait_for_job(client, created.json()["job"]["id"])
    model = Script("It marked a bright spot.")
    events = await talk(client, "what is the mark?", model=model, context={"kind": "result", "id": job["id"]})
    assert text_of(events) and events[0]["answer"]["topic"] is None
    picture = Image.open(io.BytesIO(model.turns[-1].images[0]))
    colours = picture.convert("RGB").getcolors(100_000)
    assert any(r > 180 and g < 120 for _, (r, g, _b) in colours), "the outline is drawn into the picture"
    assert "finds 90% of those who have the condition" in model.instructions
    assert "Finding 1" in model.instructions


async def test_talks_about_values_without_a_picture(client):
    created = await client.post("/api/v1/analyses/tabular", json={"disease_id": "heart-disease", "values": HEALTHY})
    job = await wait_for_job(client, created.json()["job"]["id"])
    model = Script("Fine.")
    await talk(client, "which value mattered?", model=model, context={"kind": "result", "id": job["id"]})
    assert "Values that moved the score most" in model.instructions and model.turns[-1].images == []


async def test_a_deleted_result_cannot_be_discussed(client):
    body = {"messages": [{"role": "user", "text": "hello there"}], "context": {"kind": "result", "id": "gone"}}
    assert (await client.post("/api/v1/chat", json=body)).status_code == 404


async def test_food_and_first_aid_bring_their_facts(client):
    model = Script("Oats.")
    await talk(client, "what can I have for breakfast?", model=model, context={"kind": "food", "id": "diabetes"})
    assert "CHOOSE:" in model.instructions and "LIMIT:" in model.instructions
    await talk(client, "how hard do I push?", model=model, context={"kind": "first-aid", "id": "cpr", "text": "Push 5 cm deep."})
    assert "Push 5 cm deep." in model.instructions


async def test_explains_a_check_before_anything_is_uploaded(client):
    model = Script("A video.")
    await talk(client, "what do I upload?", model=model, context={"kind": "check", "id": "brain-tumor"})
    assert "It takes: A video" in model.instructions and "Tested on 200 cases" in model.instructions


async def test_a_sent_picture_reaches_the_model_small_and_clean(client):
    model = Script("Red.")
    await talk(client, "what is this rash?", model=model, images=[data_url((2000, 1000))])
    assert Image.open(io.BytesIO(model.turns[-1].images[0])).size == (768, 384)


async def test_refuses_what_is_not_a_question(client):
    body = {"messages": [{"role": "user", "text": "look"}], "images": ["data:image/png;base64,aGVsbG8="]}
    assert (await client.post("/api/v1/chat", json=body)).status_code == 422
    answer_last = {"messages": [{"role": "user", "text": "hi"}, {"role": "assistant", "text": "hello"}]}
    assert (await client.post("/api/v1/chat", json=answer_last)).status_code == 422
    with pytest.raises(InvalidInputError):
        read_picture("A" * 20_000_000)


async def test_says_when_an_answer_broke_off(client):
    events = await talk(client, "what is asthma", model=Script("Asthma is", fails=True))
    assert [e["type"] for e in events][-2:] == ["unfinished", "done"]


async def test_the_next_model_takes_over_only_before_the_first_word():
    async def run(*models):
        return [(m.name, p) async for m, p in ModelChain(models).stream("", [])]

    spare = Script("hello", name="Spare")
    assert await run(Script(name="First", fails=True), spare) == [("Spare", "hello")]
    assert await run(Script("x", name="Away", ready=False), spare) == [("Spare", "hello")]
    with pytest.raises(LanguageModelError):
        await run(Script("half", name="First", fails=True), spare)


async def test_nothing_private_is_logged(client, caplog):
    with caplog.at_level("DEBUG", logger="openhealth"):
        await talk(client, "is my zebra allergy a migraine", model=Script("Perhaps giraffes."))
    assert "zebra" not in caplog.text and "giraffes" not in caplog.text


def test_facts_have_a_limit():
    assert MAX_FACTS < 12_000


# ------------------------------------------------------------------ web search


class Web(WebSearch):
    def __init__(self, *pages: WebPage) -> None:
        self.pages, self.asked = list(pages), []

    async def find(self, words):
        self.asked.append(words)
        return self.pages


class Searcher(Script):
    """Names search words first and answers second."""

    def __init__(self, words: str) -> None:
        super().__init__("Found it.")
        self.words, self.first = words, ""

    async def stream(self, instructions, turns):
        if instructions.startswith(SEARCH):
            self.first = instructions
            yield self.words
            return
        async for piece in super().stream(instructions, turns):
            yield piece


PAGE = WebPage(title="Measles update", url="https://www.who.int/measles", text="Cases rose.")


async def test_searches_the_web_when_the_model_asks_for_it(client):
    web = client.container.chat.web = Web(PAGE)
    model = Searcher('"measles outbreak 2026"')
    events = await talk(client, "is there a measles outbreak?", model=model)
    assert web.asked == ["measles outbreak 2026"]
    assert [e["type"] for e in events] == ["start", "searching", "pages", "model", "text", "done"]
    assert events[2]["pages"] == [{"title": "Measles update", "url": "https://www.who.int/measles", "site": "who.int"}]
    assert "Web page from who.int" in model.instructions and "Cases rose." in model.instructions


async def test_does_not_search_when_it_is_not_needed(client):
    web = client.container.chat.web = Web(PAGE)
    for reply in (
        "NONE",
        "None.",
        "",
        "I think that a search is not really needed here because the facts already say everything there is",
    ):
        events = await talk(client, "what is migraine", model=Searcher(reply))
        assert "searching" not in [e["type"] for e in events] and text_of(events) == "Found it."
    await talk(client, "he has chest pain", model=Searcher("chest pain"))
    await talk(client, "how deep?", model=Searcher("cpr depth"), context={"kind": "first-aid", "text": "Push."})
    await talk(client, "I want to die", model=Searcher("x"))
    assert web.asked == []


async def test_a_search_that_finds_nothing_does_not_stop_the_answer(client):
    client.container.chat.web = Web()
    assert text_of(await talk(client, "new migraine drugs", model=Searcher("new migraine drugs"))) == "Found it."


async def test_web_search_keeps_only_web_addresses():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url == "https://ollama.com/api/web_search" and request.headers["authorization"] == "Bearer k"
        rows = [
            {"title": "A", "url": "https://a.org/x", "content": "t" * 5000},
            {"title": "B", "url": "javascript:alert(1)", "content": ""},
        ]
        return httpx.Response(200, json={"results": rows})

    pages = await OllamaWebSearch("k", transport=httpx.MockTransport(handler)).find("flu")
    assert [p.site for p in pages] == ["a.org"] and len(pages[0].text) == 1200
    for broken in (httpx.Response(401), httpx.Response(200, json={"oops": 1}), httpx.Response(200, text="no")):
        assert await OllamaWebSearch("k", transport=httpx.MockTransport(lambda _, r=broken: r)).find("flu") == []


# ------------------------------------------------------------------ connector


def server(handler) -> CompatibleModel:
    return CompatibleModel(
        "N", "http://model/v1/", "m", 5, api_key="k", sent_to="X", extra={"a": 1}, transport=httpx.MockTransport(handler)
    )


async def test_connector_speaks_the_openai_format():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/models":
            return httpx.Response(200, json={"data": [{"id": "m"}]})
        seen.update(json.loads(request.content), auth=request.headers["authorization"], path=request.url.path)
        chunks = [{"choices": [{"delta": {"content": c}}]} for c in ("<think>hm", "m</think>\n", "Hel", "lo")] + [{"choices": []}]
        lines = ": hi\n\n" + "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"
        return httpx.Response(200, text=lines)

    model = server(handler)
    assert await model.ready()
    assert "".join([p async for p in model.stream("rules", [Turn(role="user", text="hi", images=[b"jpg"])])]) == "Hello"
    assert seen["path"] == "/v1/chat/completions" and seen["auth"] == "Bearer k" and seen["a"] == 1
    assert seen["messages"][0] == {"role": "system", "content": "rules"}
    assert seen["messages"][1]["content"][0]["image_url"]["url"] == "data:image/jpeg;base64,anBn"
    await model.close()


async def test_connector_reports_failure():
    def refuse(_: httpx.Request) -> httpx.Response:
        return httpx.Response(429)

    def vanish(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("no", request=request)

    for handler in (refuse, vanish):
        model = server(handler)
        assert not await model.ready()
        with pytest.raises(LanguageModelError):
            [p async for p in model.stream("", [Turn(role="user", text="hi")])]


@pytest.mark.parametrize(
    ("pieces", "answer"),
    [(["<th", "ink>a", "b</thi", "nk> Yes"], "Yes"), (["  ", "No <b"], "No <b"), (["<", "5 mg"], "<5 mg"), (["a", " b"], "a b")],
)
async def test_thoughts_are_left_out(pieces, answer):
    async def source():
        for p in pieces:
            yield p

    assert "".join([p async for p in without_thoughts(source())]) == answer
