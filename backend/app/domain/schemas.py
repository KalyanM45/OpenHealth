"""Pydantic models shared by detectors, services and the HTTP API."""

from datetime import datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field


class Modality(StrEnum):
    STACK = "stack"  # video or a scan series, analysed frame by frame
    IMAGE = "image"
    TABULAR = "tabular"


class Severity(StrEnum):
    NONE = "none"
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    CRITICAL = "critical"


# ---------------------------------------------------------------- disease catalog


class ClassLabel(BaseModel):
    key: str
    name: str
    severity: Severity
    is_normal: bool = False


class FieldOption(BaseModel):
    value: float
    label: str


class FeatureField(BaseModel):
    name: str
    label: str
    group: str = "General"
    unit: str | None = None
    min: float | None = None
    max: float | None = None
    step: float = 1
    default: float
    help: str | None = None
    options: list[FieldOption] | None = None


class DiseaseSpec(BaseModel):
    id: str
    name: str
    organ: str
    height: float = Field(ge=0, le=1, description="Position on the body: 0 is the top of the head, 1 the soles")
    modality: Modality
    description: str
    image_hint: str | None = None
    finding: str | None = Field(default=None, description="What one tracked region is called, for example 'Suspected tumour'")
    classes: list[ClassLabel]  # the normal class first
    features: list[FeatureField] = []


class ModelCard(BaseModel):
    """The part of a model's manifest that people need to judge its results."""

    version: str
    algorithm: str
    trained_at: datetime
    threshold: float
    method: str
    metrics: dict[str, float]
    ci95: dict[str, tuple[float, float]]
    data_title: str
    data_url: str
    people: int
    population: str
    caveats: list[str]


class DiseaseSummary(DiseaseSpec):
    model: ModelCard | None = Field(description="Null until a trained model has passed its quality gates")
    samples: list[str] = []
    typical: dict[str, tuple[float, float]] = Field(default={}, description="Middle of the training data, per numeric feature")


class PlannedDisease(BaseModel):
    """A condition with a dataset chosen but no trained model yet."""

    id: str
    name: str
    organ: str
    height: float
    modality: Modality
    source: str


class Catalog(BaseModel):
    ready: list[DiseaseSummary]
    planned: list[PlannedDisease]


# ---------------------------------------------------------------- inference


class Contribution(BaseModel):
    """How far one value moved the result, compared with a typical value from the training data."""

    name: str
    label: str
    value: float
    typical: float
    effect: float


class FrameBox(BaseModel):
    frame: int
    box: tuple[float, float, float, float] = Field(description="x1, y1, x2, y2 as fractions of the frame")
    score: float


class FindingTrack(BaseModel):
    id: int
    score: float
    first: int
    last: int
    largest: int = Field(description="Frame in which the finding covers the largest area")
    boxes: list[FrameBox]


class FrameSet(BaseModel):
    count: int
    width: int
    height: int
    step: int = Field(description="Every n-th source frame was analysed")


class Prediction(BaseModel):
    label: ClassLabel
    score: float = Field(ge=0, le=1, description="Probability of the condition, or strength of the strongest track")
    threshold: float
    model_version: str
    inference_ms: float
    contributions: list[Contribution] = []
    tracks: list[FindingTrack] = []
    frames: FrameSet | None = None

    @property
    def borderline(self) -> bool:
        return abs(self.score - self.threshold) < 0.1


class PatientContext(BaseModel):
    age: int | None = Field(default=None, ge=0, le=120)
    sex: Literal["male", "female", "other"] | None = None
    symptoms: str | None = Field(default=None, max_length=1000)
    notes: str | None = Field(default=None, max_length=1000)


# ---------------------------------------------------------------- insights


class TreatmentOption(BaseModel):
    name: str
    description: str


class ClinicalInsight(BaseModel):
    """Structured, patient-friendly guidance generated for a prediction."""

    headline: str
    summary: str
    urgency: Literal["routine", "soon", "urgent", "emergency"]
    specialist: str
    key_facts: list[str]
    next_steps: list[str]
    treatment_options: list[TreatmentOption]
    lifestyle: list[str]
    diet_recommended: list[str]
    diet_avoid: list[str]
    warning_signs: list[str]
    questions_for_doctor: list[str]


class InsightResult(BaseModel):
    insight: ClinicalInsight
    source: Literal["llm", "knowledge_base"]
    provider: str
    disclaimer: str = (
        "OpenHealth is an educational decision-support tool, not a medical device. "
        "Results may be wrong and must be reviewed by a qualified clinician before any decision is made."
    )


# ---------------------------------------------------------------- jobs


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class JobStage(StrEnum):
    QUEUED = "queued"
    DETECTING = "detecting"
    GENERATING_INSIGHTS = "generating_insights"
    DONE = "done"


class JobError(BaseModel):
    code: str
    message: str


class AnalysisResult(BaseModel):
    prediction: Prediction
    insights: InsightResult


class AnalysisJob(BaseModel):
    id: str
    disease_id: str
    disease_name: str
    status: JobStatus = JobStatus.QUEUED
    stage: JobStage = JobStage.QUEUED
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    input_summary: dict[str, Any] = {}
    patient: PatientContext | None = None
    result: AnalysisResult | None = None
    error: JobError | None = None
    feedback: Literal["present", "absent"] | None = Field(default=None, description="Diagnosis confirmed later by a clinician")
