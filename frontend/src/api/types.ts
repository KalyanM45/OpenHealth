// Mirrors backend/app/domain/schemas.py and backend/app/monitoring/service.py

export type Modality = "stack" | "image" | "tabular";

export interface ClassLabel {
  key: string;
  name: string;
  severity: "none" | "low" | "moderate" | "high" | "critical";
  is_normal: boolean;
}

export interface FeatureField {
  name: string;
  label: string;
  group: string;
  unit: string | null;
  min: number | null;
  max: number | null;
  step: number;
  default: number;
  help: string | null;
  options: { value: number; label: string }[] | null;
}

export interface ModelCard {
  version: string;
  algorithm: string;
  trained_at: string;
  threshold: number;
  method: string;
  metrics: Record<string, number>;
  ci95: Record<string, [number, number]>;
  data_title: string;
  data_url: string;
  people: number;
  population: string;
  caveats: string[];
}

export interface Condition {
  id: string;
  name: string;
  organ: string;
  height: number;
  modality: Modality;
  description: string;
  image_hint: string | null;
  finding: string | null;
  classes: ClassLabel[];
  features: FeatureField[];
  model: ModelCard | null;
  samples: string[];
  /** The middle 60% of the training data, per numeric feature. */
  typical: Record<string, [number, number]>;
}

export interface PlannedCondition {
  id: string;
  name: string;
  organ: string;
  height: number;
  modality: Modality;
  source: string;
}

export interface Catalog {
  ready: Condition[];
  planned: PlannedCondition[];
}

export interface FrameBox {
  frame: number;
  box: [number, number, number, number];
  score: number;
}

export interface FindingTrack {
  id: number;
  score: number;
  first: number;
  last: number;
  largest: number;
  boxes: FrameBox[];
}

export interface Contribution {
  name: string;
  label: string;
  value: number;
  typical: number;
  effect: number;
}

export interface Prediction {
  label: ClassLabel;
  score: number;
  threshold: number;
  model_version: string;
  inference_ms: number;
  contributions: Contribution[];
  tracks: FindingTrack[];
  frames: { count: number; width: number; height: number; step: number } | null;
}

export interface Insight {
  headline: string;
  summary: string;
  urgency: "routine" | "soon" | "urgent" | "emergency";
  specialist: string;
  key_facts: string[];
  next_steps: string[];
  treatment_options: { name: string; description: string }[];
  lifestyle: string[];
  diet_recommended: string[];
  diet_avoid: string[];
  warning_signs: string[];
  questions_for_doctor: string[];
}

export interface AnalysisJob {
  id: string;
  disease_id: string;
  disease_name: string;
  status: "queued" | "running" | "succeeded" | "failed";
  stage: "queued" | "detecting" | "generating_insights" | "done";
  created_at: string;
  input_summary: { type?: string; values?: Record<string, string>; frames?: number };
  result: { prediction: Prediction; insights: { insight: Insight; source: "llm" | "knowledge_base"; disclaimer: string } } | null;
  error: { code: string; message: string } | null;
  feedback: "present" | "absent" | null;
}

export interface ModelHealth {
  disease_id: string;
  name: string;
  version: string;
  analyses: number;
  needed_for_drift: number;
  drift: { label: string; psi: number; status: "stable" | "watch" | "shifted" }[];
  flag_rate: number | null;
  median_ms: number | null;
  confirmed: number;
  agreed: number;
}

// Mirrors backend/app/tools

export interface Medicine {
  asked: string;
  /** The same substance under its US name, not a brand. */
  synonym: boolean;
  ingredients: string[];
  label: {
    product: string;
    maker: string | null;
    over_the_counter: boolean;
    updated: string;
    url: string;
    parts: { title: string; text: string }[];
  } | null;
}

export interface PhotoReading {
  names: string[];
  text: string[];
}

export interface Answer {
  question: string;
  emergency: string | null;
  crisis: boolean;
  topic: {
    title: string;
    url: string;
    groups: string[];
    sections: { heading: string; body: (string | string[])[]; asked: boolean }[];
  } | null;
  others: string[];
  written: string | null;
}

export interface Diet {
  id: string;
  name: string;
  aim: string;
}

export interface Food {
  name: string;
  group: string;
  why: string[];
  fdc_id: number;
}

export interface DietPlan extends Diet {
  notes: string[];
  choose: Food[];
  limit: Food[];
}
