"""Gemini-backed insight provider using structured (JSON schema) output."""

import asyncio

from app.core.exceptions import InsightGenerationError
from app.core.logging import get_logger
from app.domain.schemas import ClinicalInsight, DiseaseSpec, InsightResult, PatientContext, Prediction
from app.insights.base import InsightProvider, TextWriter

logger = get_logger("insights.gemini")

SYSTEM_PROMPT = """You are a careful clinical information assistant inside OpenHealth, an AI screening tool.
An AI model has analysed a patient's medical data and produced a finding. Explain it to the patient in plain,
calm, accurate language and help them prepare for a conversation with their doctor.

Rules:
- The AI finding is a screening result, NOT a diagnosis. Say so where relevant and never claim certainty.
- If the result is described as borderline, emphasise uncertainty and the need for confirmatory testing.
- Describe treatment options as what clinicians commonly consider; never prescribe drugs or doses.
- Key facts must be well-established, general medical knowledge. Do not invent statistics or cite studies.
- Urgency: 'emergency' only for findings that commonly need same-day care; 'routine' for normal results.
- Keep each list item to one or two sentences. 3-6 items per list.
"""


def build_prompt(spec: DiseaseSpec, prediction: Prediction, patient: PatientContext | None) -> str:
    lines = [
        f"Screening area: {spec.name} ({spec.organ}) - {spec.description}",
        f"AI finding: {prediction.label.name}{' (borderline)' if prediction.borderline else ''}",
        f"Model score: {prediction.score:.0%}, flagged from {prediction.threshold:.0%}",
    ]
    if prediction.frames:
        lines.append(f"Regions followed through the {prediction.frames.count}-slice scan: {len(prediction.tracks)}")
    if prediction.contributions:
        top = ", ".join(f"{c.label} {c.value:g} (typical {c.typical:g})" for c in prediction.contributions[:5])
        lines.append(f"Values that moved the score most: {top}")
    if patient:
        details = {
            "Age": patient.age,
            "Sex": patient.sex,
            "Reported symptoms": patient.symptoms,
            "Additional notes": patient.notes,
        }
        context = "\n".join(f"  - {k}: {v}" for k, v in details.items() if v not in (None, ""))
        if context:
            lines.append(f"Patient context (personalise the guidance to it):\n{context}")
    return "\n".join(lines)


class GeminiInsightProvider(InsightProvider):
    name = "gemini"

    def __init__(self, api_key: str, model: str, timeout_seconds: float) -> None:
        from google import genai

        self._client = genai.Client(api_key=api_key)
        self.model = model
        self.timeout_seconds = timeout_seconds

    async def generate(self, spec: DiseaseSpec, prediction: Prediction, patient: PatientContext | None) -> InsightResult:
        from google.genai import types

        prompt = build_prompt(spec, prediction, patient)
        config = types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            response_mime_type="application/json",
            response_schema=ClinicalInsight,
            temperature=0.3,
        )
        try:
            response = await asyncio.wait_for(
                self._client.aio.models.generate_content(model=self.model, contents=prompt, config=config),
                timeout=self.timeout_seconds,
            )
            insight = ClinicalInsight.model_validate_json(response.text or "")
        except TimeoutError as exc:
            raise InsightGenerationError("The insight model timed out") from exc
        except Exception as exc:
            raise InsightGenerationError("The insight model returned an unusable response", details={"reason": str(exc)}) from exc
        logger.info("Generated insights", extra={"disease": spec.id, "label": prediction.label.key, "model": self.model})
        return InsightResult(insight=insight, source="llm", provider=f"gemini:{self.model}")


class GeminiWriter(TextWriter):
    """Plain-text answers for the Ask tool."""

    def __init__(self, api_key: str, model: str, timeout_seconds: float) -> None:
        from google import genai

        self._client = genai.Client(api_key=api_key)
        self.model = model
        self.timeout_seconds = timeout_seconds

    async def write(self, instructions: str, prompt: str) -> str:
        from google.genai import types

        config = types.GenerateContentConfig(system_instruction=instructions, temperature=0.2)
        try:
            response = await asyncio.wait_for(
                self._client.aio.models.generate_content(model=self.model, contents=prompt, config=config),
                timeout=self.timeout_seconds,
            )
        except TimeoutError as exc:
            raise InsightGenerationError("The language model timed out") from exc
        except Exception as exc:
            raise InsightGenerationError("The language model failed") from exc
        if not response.text:
            raise InsightGenerationError("The language model returned nothing")
        return response.text.strip()
