// Mirrors backend/app/domain/schemas.py and backend/app/monitoring/service.py

export type Modality = "stack" | "image" | "tabular" | "signal";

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
  /** What one picture of the input is called. */
  unit: "slice" | "frame" | "image" | "beat" | "second";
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
  /** What it resembles, when the model can tell kinds apart. */
  kind: string | null;
}

export interface Contribution {
  name: string;
  label: string;
  value: number;
  typical: number;
  effect: number;
}

export interface TraceMark {
  /** Seconds from the beginning. */
  start: number;
  end: number;
  kind: string;
  score: number;
}

/** A recording as it is drawn, and what was marked in it. */
export interface Trace {
  rate: number;
  seconds: number;
  points: number[];
  /** How many beats or seconds were judged. */
  pieces: number;
  marked: number;
  pulse: number | null;
  marks: TraceMark[];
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
  trace?: Trace | null;
  /** For models that sort pictures: every kind it knows, the shown one first. */
  kinds: { name: string; share: number; flagged: boolean }[];
  /** Rows of 0 to 1: how much each part of the picture spoke for the first kind. */
  heat: number[][];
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
  /** The example it was made from. Empty for someone's own input. */
  sample?: string | null;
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
  /** Names like the one typed, when nothing was found under it. */
  close: string[];
  /** Several medicines at once, that are not sold as one product. */
  several: string[];
  mentions: { medicine: string; about: string; text: string }[];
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
}

/** What the person is looking at while they ask. */
export interface ChatContext {
  kind: "result" | "check" | "food" | "medicine" | "first-aid" | "none";
  id?: string;
  text?: string;
}

export interface ChatRequest {
  messages: { role: "user" | "assistant"; text: string }[];
  context: ChatContext;
  images: string[];
}

export interface WebPage {
  title: string;
  url: string;
  site: string;
}

export type ChatEvent =
  | { type: "start"; answer: Answer }
  | { type: "model"; model: string; sent_to: string | null }
  | { type: "text"; text: string }
  | { type: "searching" }
  | { type: "pages"; pages: WebPage[] }
  | { type: "no_model" | "unfinished" | "done" };

/** Which model answers, and which company receives what is typed. No company means it stays on this computer. */
export interface ChatStatus {
  model: string | null;
  sent_to: string | null;
  /** Whether the model can search the web. */
  web?: boolean;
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
  /** Everyday words that also find it, such as "fish" for salmon. */
  tags?: string[];
}

export interface DietPlan extends Diet {
  /** What was left out, such as "fish". */
  without?: string[];
  notes: string[];
  choose: Food[];
  limit: Food[];
}
