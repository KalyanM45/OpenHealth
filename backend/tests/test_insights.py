import pytest

from app.detectors.catalog import DEFINITIONS
from app.domain.schemas import Contribution, PatientContext, Prediction
from app.insights.base import FallbackInsightProvider, InsightProvider
from app.insights.gemini import build_prompt
from app.insights.knowledge_base import KnowledgeBaseInsightProvider
from tests.conftest import BRAIN, HEART


def predict(spec, flagged: bool = True, score: float = 0.95) -> Prediction:
    label = next(c for c in spec.classes if c.is_normal != flagged)
    age = Contribution(name="age", label="Age", value=61, typical=54, effect=0.1)
    return Prediction(label=label, score=score, threshold=0.5, model_version="v", inference_ms=1, contributions=[age])


class Broken(InsightProvider):
    name = "broken"

    async def generate(self, spec, prediction, patient):
        raise RuntimeError("LLM down")


async def test_falls_back_to_built_in_notes() -> None:
    provider = FallbackInsightProvider(Broken(), KnowledgeBaseInsightProvider())
    result = await provider.generate(BRAIN, predict(BRAIN), None)
    assert result.source == "knowledge_base" and result.insight.headline


@pytest.mark.parametrize("spec", DEFINITIONS, ids=lambda d: d.id)
async def test_every_condition_has_its_own_notes(spec) -> None:
    provider = KnowledgeBaseInsightProvider()
    found = (await provider.generate(spec, predict(spec), None)).insight
    clear = (await provider.generate(spec, predict(spec, flagged=False, score=0.05), None)).insight
    assert found.next_steps and found.treatment_options and found.warning_signs
    assert "No signs" not in found.headline
    assert clear.urgency == "routine"


async def test_borderline_results_say_so() -> None:
    result = await KnowledgeBaseInsightProvider().generate(HEART, predict(HEART, score=0.51), None)
    assert "close to the cut-off" in result.insight.next_steps[0]


def test_prompt_includes_result_and_only_the_context_given() -> None:
    prompt = build_prompt(HEART, predict(HEART), PatientContext(age=61, symptoms="chest pain for 3 months"))
    assert "flagged from 50%" in prompt and "Age 61 (typical 54)" in prompt
    assert "chest pain for 3 months" in prompt and "Additional notes" not in prompt
